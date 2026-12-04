#!/system/bin/sh
[ "$(getprop ro.board.platform)" = sdm845 ] || return 1
# Detect each compatibility dimension independently.
kernel_release=$(uname -r) || return 1
case "$kernel_release" in
  4.9.*) kernel_family=4.9 ;;
  4.19.*) kernel_family=4.19 ;;
  *) return 1 ;;
esac
android_sdk=$(getprop ro.build.version.sdk)
case "$android_sdk" in 35|36|37) ;; *) return 1 ;; esac
# Only this combination is validated by the experimental branch.
[ "$kernel_family" = 4.9 ] && [ "$android_sdk" = 35 ] || return 1
# RTB depends on the ROM policy, not solely on kernel or Android.
[ "$(getprop -Z persist.camera.dualcam.mode)" = u:object_r:camera_prop:s0 ] || return 1
rtb_profile=stock
compat_profile=android35-kernel49
DEVICES="$(getprop ro.product.device) $(getprop ro.product.vendor.device) $(getprop ro.product.system.device) $(getprop ro.product.odm.device) $(getprop ro.build.product)"
MODEL="$(getprop ro.product.model)"
case "$MODEL" in
  A6000|A6003|"ONEPLUS A6000"|"ONEPLUS A6003") device=enchilada ;;
  A6010|A6013|"ONEPLUS A6010"|"ONEPLUS A6013") device=fajita ;;
  *) case " $DEVICES " in
    *" enchilada "*|*" OnePlus6 "*) device=enchilada ;;
    *" fajita "*|*" OnePlus6T "*) device=fajita ;;
    *) return 1 ;;
  esac ;;
esac
