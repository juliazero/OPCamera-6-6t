#include <hardware/camera3.h>
#include <android/log.h>
#include <dlfcn.h>
#include <errno.h>
#include <inttypes.h>
#include <pthread.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#define TAG "OPCameraHFR"
#define LOGI(...) __android_log_print(ANDROID_LOG_INFO,TAG,__VA_ARGS__)
#define LOGE(...) __android_log_print(ANDROID_LOG_ERROR,TAG,__VA_ARGS__)
#define SLOT_COUNT 4096u
#define SLOT_MASK (SLOT_COUNT-1u)

_Static_assert(sizeof(void*)==4,"ARM32 HAL required");
_Static_assert(sizeof(camera_module_t)==176,"OOS11 camera module ABI");
_Static_assert(sizeof(hw_device_t)==64,"OOS11 device ABI");

struct slot { uint32_t frame; int fps; uint64_t shutter; int valid; };
struct wrap {
    struct wrap *next;
    camera3_device_t *dev;
    camera3_device_ops_t *original_ops;
    camera3_device_ops_t ops;
    int (*original_close)(hw_device_t*);
    camera3_callback_ops_t callbacks;
    const camera3_callback_ops_t *framework;
    pthread_mutex_t lock;
    int rear, hfr, fps;
    unsigned corrected, missing;
    struct slot slots[SLOT_COUNT];
};
static pthread_mutex_t global_lock=PTHREAD_MUTEX_INITIALIZER;
static struct wrap *devices;
static void *real_handle;
static camera_module_t *real_module;
static hw_module_methods_t module_methods;
static int (*find_entry)(const camera_metadata_t*,uint32_t,camera_metadata_entry_t*);
static camera_metadata_t *(*clone_md)(const camera_metadata_t*);
static int (*update_md)(camera_metadata_t*,size_t,const void*,size_t,camera_metadata_entry_t*);
static void (*free_md)(camera_metadata_t*);

__attribute__((visibility("default"))) camera_module_t HMI;
static struct wrap *lookup(const camera3_device_t *dev) {
    pthread_mutex_lock(&global_lock);
    struct wrap *w=devices;
    while(w && w->dev!=dev) w=w->next;
    pthread_mutex_unlock(&global_lock);
    return w;
}
static struct wrap *from_cb(const camera3_callback_ops_t *cb) {
    return (struct wrap*)((char*)cb - offsetof(struct wrap,callbacks));
}
static int frame_period_match(uint64_t shutter,int64_t sensor,int fps) {
    if(sensor<=0 || (uint64_t)sensor<=shutter || (fps!=240 && fps!=480)) return 0;
    uint64_t delta=(uint64_t)sensor-shutter;
    uint64_t scaled=delta*(uint64_t)fps;
    // The bad HAL result uses another frame's timestamp in the same HFR batch.
    // Require an integral forward frame step, within 10 us.
    if(delta>34000000ULL) return 0;
    uint64_t steps=(scaled+500000000ULL)/1000000000ULL;
    if(steps<1 || steps>(uint64_t)(fps/30-1)) return 0;
    uint64_t ideal=steps*1000000000ULL;
    uint64_t error=scaled>ideal?scaled-ideal:ideal-scaled;
    return error<=10000ULL*(uint64_t)fps;
}
static void notify_proxy(const camera3_callback_ops_t *cb,const camera3_notify_msg_t *msg) {
    struct wrap *w=from_cb(cb);
    if(msg && msg->type==CAMERA3_MSG_SHUTTER) {
        uint32_t frame=msg->message.shutter.frame_number;
        pthread_mutex_lock(&w->lock);
        struct slot *s=&w->slots[frame&SLOT_MASK];
        if(s->valid && s->frame==frame) s->shutter=msg->message.shutter.timestamp;
        pthread_mutex_unlock(&w->lock);
    }
    w->framework->notify(w->framework,msg);
}
static void result_proxy(const camera3_callback_ops_t *cb,const camera3_capture_result_t *r) {
    struct wrap *w=from_cb(cb);
    if(!r || !r->result) { w->framework->process_capture_result(w->framework,r);return; }
    uint64_t shutter=0;int fps=0;
    pthread_mutex_lock(&w->lock);
    struct slot *s=&w->slots[r->frame_number&SLOT_MASK];
    if(s->valid && s->frame==r->frame_number) { shutter=s->shutter;fps=s->fps; }
    pthread_mutex_unlock(&w->lock);
    if(fps && find_entry && clone_md && update_md && free_md) {
        camera_metadata_entry_t entry;
        if(!find_entry(r->result,ANDROID_SENSOR_TIMESTAMP,&entry) && entry.type==TYPE_INT64 && entry.count==1) {
            int64_t ts=entry.data.i64[0];
            if(!shutter) {
                pthread_mutex_lock(&w->lock);
                unsigned n=++w->missing;
                pthread_mutex_unlock(&w->lock);
                if(n<=3) LOGI("HFR frame %u metadata before shutter",r->frame_number);
            } else if(frame_period_match(shutter,ts,fps)) {
                camera_metadata_t *copy=clone_md(r->result);
                int64_t actual=(int64_t)shutter;
                if(copy && !update_md(copy,entry.index,&actual,1,NULL)) {
                    camera3_capture_result_t result={0};
                    memcpy(&result,r,offsetof(camera3_capture_result_t,num_physcam_metadata));
                    if(w->dev->common.version>=CAMERA_DEVICE_API_VERSION_3_5) result=*r;
                    result.result=copy;
                    pthread_mutex_lock(&w->lock);
                    unsigned n=++w->corrected;
                    pthread_mutex_unlock(&w->lock);
                    if(n<=8 || !(n%240)) LOGI("HFR %d frame %u: %" PRId64 " -> %" PRId64 " (corrected %u)",fps,r->frame_number,ts,actual,n);
                    w->framework->process_capture_result(w->framework,&result);
                    free_md(copy);
                    return;
                }
                if(copy) free_md(copy);
            }
        }
    }
    w->framework->process_capture_result(w->framework,r);
}
static int init_proxy(const camera3_device_t *dev,const camera3_callback_ops_t *cb) {
    struct wrap *w=lookup(dev);
    if(!w || !cb) return -EINVAL;
    w->framework=cb;
    return w->original_ops->initialize(dev,&w->callbacks);
}
static int config_proxy(const camera3_device_t *dev,camera3_stream_configuration_t *cfg) {
    struct wrap *w=lookup(dev);
    if(!w || !cfg) return -EINVAL;
    int rc=w->original_ops->configure_streams(dev,cfg);
    if(!rc) {
        pthread_mutex_lock(&w->lock);
        w->hfr=w->rear && cfg->operation_mode==CAMERA3_STREAM_CONFIGURATION_CONSTRAINED_HIGH_SPEED_MODE;
        w->fps=0;
        memset(w->slots,0,sizeof(w->slots));
        pthread_mutex_unlock(&w->lock);
        if(w->hfr) LOGI("Constrained high-speed stream configured");
    }
    return rc;
}
static int request_proxy(const camera3_device_t *dev,camera3_capture_request_t *r) {
    struct wrap *w=lookup(dev);
    if(!w || !r) return -EINVAL;
    pthread_mutex_lock(&w->lock);
    if(w->hfr) {
        if(r->settings && find_entry) {
            camera_metadata_entry_t e;
            w->fps=0;
            if(!find_entry(r->settings,ANDROID_CONTROL_AE_TARGET_FPS_RANGE,&e) &&
               e.type==TYPE_INT32 && e.count==2 && (e.data.i32[1]==240 || e.data.i32[1]==480)) w->fps=e.data.i32[1];
        }
        struct slot *s=&w->slots[r->frame_number&SLOT_MASK];
        *s=(struct slot){r->frame_number,w->fps,0,1};
    }
    pthread_mutex_unlock(&w->lock);
    return w->original_ops->process_capture_request(dev,r);
}
static int close_proxy(hw_device_t *dev) {
    struct wrap *w=lookup((camera3_device_t*)dev);
    if(!w) return -EINVAL;
    w->dev->ops=w->original_ops;
    dev->close=w->original_close;
    int rc=w->original_close(dev);
    pthread_mutex_lock(&global_lock);
    struct wrap **p=&devices;
    while(*p && *p!=w) p=&(*p)->next;
    if(*p) *p=w->next;
    pthread_mutex_unlock(&global_lock);
    LOGI("Closed camera: corrected=%u metadata-before-shutter=%u",w->corrected,w->missing);
    pthread_mutex_destroy(&w->lock);free(w);return rc;
}
static int wrap_device(const char *id,hw_device_t **out) {
    if(!id || strcmp(id,"0")) return 0;
    if(!out || !*out || (*out)->version<CAMERA_DEVICE_API_VERSION_3_0 || (*out)->version>=0x400) return 0;
    camera3_device_t *dev=(camera3_device_t*)*out;
    if(!dev->ops || !dev->ops->initialize || !dev->ops->configure_streams || !dev->ops->process_capture_request) return 0;
    struct wrap *w=calloc(1,sizeof(*w));
    if(!w) return 0; // Keep original HAL functional if allocation fails.
    if(pthread_mutex_init(&w->lock,NULL)) {free(w);return 0;}
    w->dev=dev;w->original_ops=dev->ops;w->ops=*dev->ops;w->original_close=dev->common.close;
    w->rear=id && !strcmp(id,"0");
    w->ops.initialize=init_proxy;w->ops.configure_streams=config_proxy;w->ops.process_capture_request=request_proxy;
    w->callbacks.notify=notify_proxy;w->callbacks.process_capture_result=result_proxy;
    pthread_mutex_lock(&global_lock);w->next=devices;devices=w;pthread_mutex_unlock(&global_lock);
    dev->ops=&w->ops;dev->common.close=close_proxy;
    return 0;
}
static int open_proxy(const hw_module_t *module,const char *id,hw_device_t **out) {
    (void)module;
    if(!real_module) return -ENODEV;
    int rc=real_module->common.methods->open(&real_module->common,id,out);
    if(!rc) wrap_device(id,out);
    return rc;
}
static int open_legacy_proxy(const hw_module_t *module,const char *id,uint32_t version,hw_device_t **out) {
    (void)module;
    if(!real_module || !real_module->open_legacy) return -ENOSYS;
    int rc=real_module->open_legacy(&real_module->common,id,version,out);
    if(!rc) wrap_device(id,out);
    return rc;
}
__attribute__((constructor)) static void load_original(void) {
    real_handle=dlopen("/vendor/lib/hw/camera.qcom.stock.so",RTLD_NOW|RTLD_LOCAL);
    if(!real_handle) {LOGE("Cannot load stock HAL: %s",dlerror());return;}
    real_module=dlsym(real_handle,"HMI");
    if(!real_module || !real_module->common.methods || !real_module->common.methods->open ||
       real_module->common.tag!=HARDWARE_MODULE_TAG || strcmp(real_module->common.id,CAMERA_HARDWARE_MODULE_ID)) {
        LOGE("Stock HAL ABI rejected");real_module=NULL;return;
    }
    find_entry=dlsym(real_handle,"find_camera_metadata_entry");
    clone_md=dlsym(real_handle,"clone_camera_metadata");
    update_md=dlsym(real_handle,"update_camera_metadata_entry");
    free_md=dlsym(real_handle,"free_camera_metadata");
    real_module->common.dso=real_handle;HMI=*real_module;module_methods=*real_module->common.methods;module_methods.open=open_proxy;HMI.common.methods=&module_methods;
    if(real_module->open_legacy)HMI.open_legacy=open_legacy_proxy;
    LOGI("Stock HAL loaded, timestamp normalization available=%d",!!(find_entry && clone_md && update_md && free_md));
}

__attribute__((visibility("default"))) void ChiEntry(void *ops) {
    void (*entry)(void*)=real_handle ? dlsym(real_handle,"ChiEntry") : NULL;
    if(entry) entry(ops);
    else LOGE("Stock ChiEntry is unavailable");
}
