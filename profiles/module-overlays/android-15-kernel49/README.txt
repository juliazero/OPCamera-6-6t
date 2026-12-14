OPCamera for OnePlus 6 / 6T
OxygenOS Camera 3.14.40
Android 15 (SDK 35) / kernel 4.9, Snapdragon 845. Experimental.
Requires the verified legacy GraphicBuffer ABI and stock RTB camera_prop context.

Requirements
------------
APatch / KernelSU: enable a mounting metamodule with vendor support,
such as Hybrid Mount, and reboot.
Magisk: No separate metamodule is needed.
KernelSU / KernelSU Next: disable Umount modules in the manager settings
and reboot. This global setting also affects other apps using default profiles.

Installation
------------
1. Download the latest module ZIP.
2. Remove any user-installed OnePlus Camera APK or app update, if present.
3. Install the ZIP in your root manager (not in recovery).
4. Reboot.
5. Check the module status, then open Camera.

For updates, install the new ZIP over the existing module and reboot.
When upgrading from version 1.0.0 or a test user APK, uninstall the old app once. This resets camera settings but does not delete photos or videos. Reinstall the module after a ROM update that changes the graphics ABI.

Module status
-------------
[?] Checking... - startup checks in progress.
[✓] Working - startup readiness checks passed and the identity broker is listening.
[✗] Not working - check status.log in the module directory.

Checks cover the selected profile, native mounts, graphics ABI, system APKs,
SELinux and camera Binder registration. The checks do not open the camera
or take a picture.

Compatibility
-------------
OnePlus 6T has been tested. OnePlus 6 and KernelSU require hardware validation.
Mounting backends require further device testing.

ROM-bundled camera components are replaced systemlessly where supported.
Disable the module and reboot to restore the ROM's original camera components.
ROM signature conflicts may require manual resolution.
OnePlusCameraService contains the identity broker; only the separate
supervised worker runs as root. The installer does not uninstall packages
or clear app data. Reinstall after ROM updates that change the graphics ABI.

Full instructions:
https://github.com/juliazero/OPCamera-6-6t/blob/main/README.md#installation

See CHANGELOG.md for changes and SHA256SUMS.txt for payload hashes.
