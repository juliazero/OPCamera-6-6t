EXPERIMENTAL OPCamera for OnePlus 6 / 6T
Android 15 (SDK 35) / kernel 4.9 only.
Requires the verified GraphicBuffer ABI and the existing stock RTB
camera_prop context. No SELinux changes. Tested on crDroid 15, OnePlus
6T. Other ROMs and OnePlus 6 require physical validation. Use the Android 17 / kernel 4.19 profile for the existing supported release. The universal package uses a shared root-manager update feed.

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
