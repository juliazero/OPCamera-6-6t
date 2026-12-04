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
