OPCamera for OnePlus 6 / 6T
OxygenOS Camera 3.14.40 on Android 17 (SDK 37) / kernel 4.19, Snapdragon 845.

Install through your root manager and reboot. APatch and KernelSU require
an enabled vendor-capable mounting metamodule. Magisk is tested on 6T;
OnePlus 6, APatch and KernelSU require further hardware validation.
For KernelSU / KernelSU Next, disable Umount modules in the manager
settings and reboot. Otherwise the system APK may be hidden from app
processes, causing missing icons, labels or startup failures. This global
setting affects other apps using default profiles.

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
