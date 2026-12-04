EXPERIMENTAL KERNEL 4.9 BRANCH
Not an official release. Android 15 crDroid tests in progress; rear portrait
and intermittent high-speed failures are unresolved. Requires an existing
camera_prop context for persist.camera.dualcam.mode. No SELinux changes.

OPCamera for OnePlus 6 / 6T
OxygenOS Camera 3.14.40 on Android 17 (SDK 37), Snapdragon 845.

Install through your root manager and reboot. APatch and KernelSU require
an enabled vendor-capable mounting metamodule. Magisk is tested on 6T;
OnePlus 6, APatch and KernelSU require further hardware validation.
The module status and status.log report compatibility. The camera is
mounted under /system/app/OnePlusCamera and registered by Android at boot.
OnePlusCameraService contains the identity broker; only the separate
supervised worker runs as root.
For migration from version 1.0.0 or a test user APK, uninstall the old app
once before installing the module. App settings will reset. The installer
never removes packages or clears app data. ROM-bundled camera and service
APKs in supported directories are masked systemlessly. Disabling the
module removes its mounts after reboot. ROM signature conflicts may
require manual resolution. See CHANGELOG.md and SHA256SUMS.txt.
