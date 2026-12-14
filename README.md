# OPCamera for OnePlus 6 / 6T

A port of the original OxygenOS Camera 3.14.40 for supported Android custom ROMs.
It runs as a systemless root module and retains the original camera interface
and device-specific image processing.

[Download the latest release](https://github.com/juliazero/OPCamera-6-6t/releases/latest) | [Changelog](module/CHANGELOG.md) | [Installation](#installation)

## Compatibility

- OnePlus 6T: tested on LineageOS 24, Evolution X 17 and DerpFest 17.
- OnePlus 6: supported by the installer, not yet tested on hardware.
- Root: Magisk and APatch; KernelSU hardware validation pending.

| Android | Kernel | Status |
| --- | --- | --- |
| 17 (SDK 37) | 4.19 | Supported |
| 15 (SDK 35) | 4.9 | Experimental |
| 16 (SDK 36) | - | Not supported |

Android 15 requires a verified legacy GraphicBuffer ABI and the stock RTB policy.
Android 17 uses the modern GraphicBuffer ABI and vendor RTB profile.
The installer automatically selects the compatible profile from a single ZIP.

Other ROMs may work, but compatibility depends on their camera stack.
SELinux can remain Enforcing.

OxygenOS Gallery is not supported by this port. It may work if installed,
but compatibility is not guaranteed. The camera prefers it when available
and otherwise opens a compatible gallery.

## Installation

### Requirements

- OnePlus 6 / 6T running a supported Android version (see Compatibility above).
- Magisk, APatch or KernelSU (including KernelSU Next).
- **APatch / KernelSU:** install and enable a mounting metamodule with vendor support, such as [Hybrid Mount](https://github.com/Hybrid-Mount/meta-hybrid_mount), then reboot.
- **Magisk:** No separate metamodule is needed.
- **KernelSU / KernelSU Next:** disable **Umount modules** in the manager settings and reboot. This global setting also affects other apps using default profiles.

Magic Mount, OverlayFS and other mounting backends require validation on the OnePlus 6 / 6T.

### Steps

1. Download the latest module ZIP from [Releases](https://github.com/juliazero/OPCamera-6-6t/releases/latest).
2. Remove any user-installed OnePlus Camera APK or app update, if present.
3. Install the ZIP in your root manager (not in recovery).
4. Reboot.
5. Check the module status in the root manager, then open Camera.

ROM-bundled camera components are replaced systemlessly where supported.
For updates, install the new ZIP over the existing module and reboot.

When upgrading from version 1.0.0 or a test user APK, uninstall the old app once. This resets camera settings but does not delete photos or videos. Reinstall the module after a ROM update that changes the graphics ABI.

### Module status

| Status | Meaning |
| --- | --- |
| [?] Checking... | Startup checks in progress. |
| [✓] Working | Startup readiness checks passed and the identity broker is listening. |
| [✗] Not working | An issue was detected. See `status.log`. |

The selected profile is verified during installation. Startup checks verify native payload mounts, the graphics ABI, system APKs, SELinux and camera Binder registration before starting the identity broker. They do not open the camera or take a picture.

## Troubleshooting

If the camera does not work, check that the required metamodule is enabled and
that the device has rebooted. See `status.log` in
`/data/adb/modules/opcamera_6_6t/`.

[Report an issue](https://github.com/juliazero/OPCamera-6-6t/issues) with your
device, ROM build, kernel, root manager, mounting backend, module version and relevant logs.

Disable the module and reboot to restore the ROM's original camera components.

## Building from source

The GitHub Actions **Build OPCamera** workflow builds the module for pull requests and manual runs.
To build locally using the same method, install Python 3.12+ and Java 25 on Linux or Windows
and run:

```sh
python build.py --online-zip --hfr-ndk PATH
```

For isolated Android 15 developer builds, use:

```sh
python build.py --online-zip --target android-15-kernel49 --hfr-ndk PATH
```

Local signed builds use the same target names with
`python -m scripts.build_local --target android-15-kernel49`.
The default is the universal package; Android 16 is intentionally rejected until validated.
See [compatibility profiles](docs/COMPATIBILITY-PROFILES.md) for the layout.

The builder fetches the required files from the official OxygenOS 11.1.2.2 OTA.
The resulting module ZIP is saved in `dist/`. Use the same signing key
for updates; CI test builds are not signed with the release key.

[Technical documentation](docs/OXYGENOS-MIGRATION.md) | [Release process](docs/RELEASING.md) | [Local builds](docs/BUILDING.md) | [Module architecture](docs/MODULE.md)
