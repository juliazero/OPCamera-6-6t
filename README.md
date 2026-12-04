# OPCamera for OnePlus 6 / 6T

A port of the original OxygenOS Camera 3.14.40 for Android 17 custom ROMs.
It runs as a systemless root module and retains the original camera interface
and device-specific image processing.

[Download the latest release](https://github.com/juliazero/OPCamera-6-6t/releases/latest) | [Changelog](module/CHANGELOG.md)

## Compatibility

- OnePlus 6T: tested on LineageOS 24, Evolution X 17 and DerpFest 17.
- OnePlus 6: supported by the installer, not yet tested on hardware.
- Root: Magisk or APatch; KernelSU support is implemented but not yet verified on hardware.

Android 17 (SDK 37) is required. Other ROMs may work, but compatibility depends on
their camera stack.

APatch and KernelSU require an enabled mounting metamodule with vendor
support. SELinux can remain Enforcing.

OxygenOS Gallery is not supported by this port. It may work if installed,
but compatibility is not guaranteed. The camera prefers it when available
and otherwise opens a compatible gallery.

## Installation

For KernelSU and KernelSU Next, disable **Umount modules** in the manager
settings before rebooting. Otherwise Android may register the camera while
its APK is hidden from the launcher and other app processes, causing a
missing icon or app name and startup failures. Reboot after changing this
setting. This global setting also affects other apps using default profiles.

1. Download the module ZIP from [Releases](https://github.com/juliazero/OPCamera-6-6t/releases).
2. If you have a user-installed OnePlus Camera APK or an app update, remove it first.
3. Install the ZIP using your root manager.
4. Reboot and open the camera.

ROM-bundled camera components are replaced systemlessly where supported.
Disable the module and reboot to restore them.

If you are upgrading from version 1.0.0 or an older user-installed APK,
uninstall the old camera app before installing the module. This resets
camera settings but does not delete photos or videos. Reinstall the module
after a ROM update that changes the graphics ABI.

## Troubleshooting

If the camera does not start, check the module status in your root manager.
If the issue persists, [open an issue](https://github.com/juliazero/OPCamera-6-6t/issues)
and include your device, ROM, root manager, module version and relevant logs.

## Building from source

The GitHub Actions **Build OPCamera** workflow builds the module automatically.
To build locally using the same method, install Python 3.12+ and Java 25 on Windows
and run:

```sh
python build.py --online-zip
```

The builder fetches the required files from the official OxygenOS 11.1.2.2 OTA.
The resulting module ZIP is saved in `dist/`. Use the same signing key
for updates; CI test builds are not signed with the release key.

[Technical documentation](docs/OXYGENOS-MIGRATION.md) | [Release process](docs/RELEASING.md)
