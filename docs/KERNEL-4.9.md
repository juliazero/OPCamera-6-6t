# Kernel 4.9 compatibility experiment

Separate branch; do not merge into main until both kernel families and
Android versions are independently validated.

## Findings on crDroid 15 (SDK 35), OnePlus 6T

- ARM32 GraphicBuffer size 160 bytes, native buffer offset 8. Both ROM
  copies match the audited layout. EIS allocation adapted at both sites.
- Rear portrait: HAL tries to set vendor.debug.camera.rtbmode to 0 and 1
  but receives PROP_ERROR_PERMISSION_DENIED. Kernel then rejects FLASH
  acquisition and IFE/CSID allocation. The one-second wait did not fix it.
- This ROM already labels the original persist.camera.dualcam.mode as
  camera_prop. Restore the original verified HAL files on this branch;
  reject installations lacking that exact context. No policy changes.
- Slow-motion: variable preview FPS avoids initial batch failure. Full
  1080p240 recording worked three times (661, 752, 712 encoded frames)
  but earlier failed with duplicate metadata timestamps. The diagnostic
  logging experiment is not yet a proven fix. 720p480 unverified.
- Rebuilt full test module with regenerated APK integrity hashes. Boot
  checks passed, effective stock HAL hashes verified, Enforcing retained.
  Rear portrait enters and saves a 4608x3456 JPEG; low-light fallback
  copied the unblurred input, so depth blur is not confirmed.
- Front portrait failed because Android 15 bundled-app scanning assigned
  primaryCpuAbi=null and did not expose APK JNI libraries. Installing
  the identical APK as a data update assigned arm64-v8a, Sensetime
  initialization returned 0 and a front portrait JPEG was saved.
  Package the 22 verified ARM64 libraries in the system app's lib/arm64
  directory and check their hashes at install and boot. System-app
  retest passed: license initialization returned 0, front and rear
  JPEGs saved, and switching both directions succeeded. Package Manager
  still reports primaryCpuAbi=null; the explicit library directory works.
- After restoring RTB, 1080p240 encoded 883 frames; 720p480 encoded
  1821 frames in a four-second test without timestamp errors. Further
  repetitions are needed to rule out the earlier intermittent failure.

The kernel version is not a substitute for checking ROM property labels
or GraphicBuffer ABI. Consider installer selection by both dimensions
rather than inferring compatibility solely from 4.9 versus 4.19.

## Full mode regression (system app with explicit ARM64 libraries)

OnePlus 6T, crDroid 15, 4.9.337-perf, APatch, SELinux Enforcing.
Tested the installed kernel49-native-test module, not a data APK update.

| Mode | Result |
| --- | --- |
| Photo rear and front | Both JPEGs saved |
| Video rear 4K60 | 233 video and 184 audio frames, MP4 saved |
| Video front 1080p30 | 116 video and 186 audio frames, MP4 saved |
| Rear/front portrait | Both JPEGs saved; camera switching works |
| Nightscape | Two JPEGs saved |
| Pro | JPEG and DNG saved; one Night-to-Pro transition stalled, retry passed |
| Time-lapse 1080p | 24 encoded frames at 5 fps capture, MP4 saved |
| Panorama | Frame attachment and JPEG save passed on stationary phone |
| Slow-motion 1080p240 | 797 encoded frames, MP4 saved |
| Slow-motion 720p480 | Failed after Panorama with duplicate timestamps, 47 frames; cold app restart and retry saved MP4 with 1823 frames |

The intermittent HFR failure is still present. Night-to-Pro stalled once
without a Java crash, and required restarting the app. A subsequent
Night-to-Pro transition and capture passed. Full visual blur, moving
panorama stitching, playback quality and long-duration stability are
not established by these tests. RAW file size was 32,584,176 bytes.
Logs are kept locally in .work/crdroid15-abi (not tracked).
No application, HAL or framework code changes were made during this
regression run.

## Idle session drain experiment

The failed Night-to-Pro transition stopped at abortCaptures() without
returning. Failed Panorama-to-HFR also showed invalid CamX metadata
slots after session replacement. On SDK 35 only, skip the explicit HAL
flush during a marked mode switch if capture state is STOPPED, the device
has not been evicted and recording has not started. stopRepeating() and
normal session replacement/close remain in use. Active capture and error
handling are unchanged.

Device tests with the signed temporary APK update:
- Night-to-Pro: two passes, both JPEGs saved in each run.
- Panorama-to-480fps: two passes, 1843 and 1847 encoded video frames.
- HFR-to-Night: existing abort path retained; capture passed.

These results are promising but do not prove that the intermittent
failures are eliminated. Full system-module regression is pending.
No timestamp validation or metadata manipulation was added.

### System module confirmation

After reboot, the kernel49-drain-test module passed boot integrity checks
(160-byte GraphicBuffer ABI, all 22 ARM64 libraries, Enforcing, broker).
The installed system APK completed two Night-to-Pro cycles with four
saved JPEGs and two Panorama-to-480fps cycles with 1852 and 1843 encoded
frames. Switching from 480 to 240 fps then produced 900 encoded frames.
All three videos were saved to MediaStore. The same application process
remained active throughout. No timestamp mismatches or camera errors
were observed in these test windows. Longer recordings, repeated stress
tests and physical image-quality checks remain outstanding.

### HFR stop and cross-application handoff

The previous HFR session retained recording=true after MediaRecorder
stop, allowing preview requests to keep targeting the encoder. On SDK35
restore preview-only repeating requests before stopping the recorder.
System-module test: 886 encoded 1080p240 frames, MP4 saved, preview-only
request confirmed. Leaving for Aperture completed flush and disconnect;
Aperture opened camera 0. Returning to OPCamera failed OEM identity
acknowledgement repeatedly, even after a later retry. Do not weaken
identity checks. This is still experimental; 480fps and full regression
of the stop change are pending.

Two obsolete local test ZIPs contain incorrect APK hashes in both
boot-status and identity-supervisor: 1.0.2-Android15-experimental and
delayed-initialization-test. Do not distribute them. KSU report of
System APK hash mismatch is consistent with the older artifact, but
the specific tester ZIP and mount state have not been verified.

### Remove obsolete portrait-open delay

The SDK35 profile previously slept for 1000 ms before opening rear
portrait camera 3. Historical logs show that the sleep did not prevent
HAL resource acquisition failures. With the current lifecycle fixes,
remove the fixed wait while keeping normal camera close and open order.

On the SDK35/kernel 4.9 test phone, R1 photo-to-portrait first-frame
latency was 2376 and 2249 ms. The candidate without the wait measured
1266 and 1223 ms. The exact updated SDK35 profile, without the separate
metadata cache experiment, measured 1264 and 1247 ms. Return to photo
measured 1278 and 1279 ms. Each test completed; no camera start failure
or app crash was observed in the measured windows. Portrait capture and
extended stress testing of the updated system module remain pending.

### HFR timestamp normalization and camera-app handoff

The original CamX HAL may reuse the last sensor timestamp in an HFR
batch for earlier frames. The framework rejects results that do not
match shutter timestamps. The ARM32 shim preserves the original
provider entry points and corrects only a forward integral frame-period
mismatch in rear constrained high-speed sessions at 240/480 FPS, when
the actual shutter timestamp for that request is available.

On crDroid 11.12 / SDK35 / OnePlus 6T, three 240 FPS recordings, three
480 FPS recordings and two 240 FPS recordings following a normal video
mode transition were saved. The shim corrected 9575 timestamps in those
sessions. A photo and two subsequent Aperture-to-OPCamera switches
also succeeded. No camera-service timestamp mismatch or native crash
was observed in these test windows. Other ROMs and OnePlus 6 hardware
remain untested. The A17 branch does not include this native shim.

The shared identity broker now accepts stale OEM identity after another
app has released all camera clients. It drains the complete CameraService
dump before accepting an idle state; failures reject the acquisition.
This is a best-effort snapshot, not an atomic camera reservation.
