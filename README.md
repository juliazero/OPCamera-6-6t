# OPCamera for OnePlus 6 / 6T

Build and install OxygenOS Camera 3.14.40 on Android 17 custom ROMs.
Tested on OnePlus 6T running LineageOS 24 with Magisk. OnePlus 6 is
supported by the installer but still needs hardware validation. KernelSU
and APatch have not been tested for this port.

## Build

Python 3.12 or newer is required. The builder reuses or downloads its
tools and uses the official OxygenOS **11.1.2.2 OnePlus 6** full OTA.
Full extraction and packaging have been tested on Windows.

Fetch only the necessary byte ranges:

```sh
python build.py --online-zip
```

Or use the same [official OTA ZIP](https://otafsg1.h2os.com/patch/amazone2/GLO/OnePlus6Oxygen/OnePlus6Oxygen_22.J.62_GLO_0620_2111252336/OnePlus6Oxygen_22.J.62_OTA_0620_all_2111252336_14afec75dd6fa.zip) from disk:

```sh
python build.py --local-zip "/path/to/oxygenos.zip"
```

Add `--offline` to use cached or locally supplied tools with the local
ZIP. A complete extracted cache also supports `--offline` on its own.
Use `--help` for tool paths, signing options and an alternative output path.

Output is `dist/OPCamera-v<version>-6-6T.zip`. The version and version
code come from [`module/module.prop`](module/module.prop). Before the first
release, local builds use `dev`. Keep the local signing key in `.keys/`
for future APK updates. An existing installation requires its original signing key.

## Install

Install the module ZIP through Magisk and reboot. The installer checks
supported devices, SDK 37, Snapdragon 845, camera library hashes and the
32-bit libui ABI. The module status in the manager reports startup checks.
If it fails, see `status.log` in the module directory.

When upgrading from the development module `fajita_hal_ab`, installation
disables the old module and any queued update. Reboot to activate
`opcamera_6_6t`. Disable the new module before re-enabling the old one.
An APK signed with a different certificate cannot be upgraded in place.

The module supplies camera-specific native fixes and an authenticated OEM
identity broker. The ROM retains its framework, cameraserver, system ABI
libraries, kernel drivers and device-specific calibration. SELinux remains
Enforcing. The original APK and all six native patch preimages match the
OnePlus 6 and 6T donor libraries. Full installation and reboot testing of
this new module packaging is pending.

## GitHub releases

**Build OPCamera** uploads a ZIP to Actions for pushes to `main`, pull
requests and manual builds. These CI ZIPs use a temporary test certificate.

To prepare an official release, open **Actions → Prepare OPCamera release →
Run workflow** on `main`. Choose `patch` (suggested), `minor`, `major`, or
`custom` with a value such as `1.0.0`. Before the first release, version is blank and versionCode is 0. The suggested bump initializes version 1.0.0. A bump increases `versionCode`
automatically. If you edit `version` and `versionCode` in
`module/module.prop` yourself, choose `current`.

The workflow builds with the release signing key from the `release`
environment (the same signing certificate as the 8T / 9R project), names the `Unreleased` changelog section after the new
version, and saves both to `main`. It creates a draft with the ZIP,
the full changelog and a short description for that version. Review the
draft and click **Publish release** as the latest release. Turn off **Create draft** to
build a signed Actions artifact without changing `main`.

Magisk checks the `updateJson` URL in the installed
module. It points to [`module/update.json`](module/update.json) in this
repository. Publishing a release as latest regenerates this feed from
the tagged `module.prop` and the release assets.

[Changelog](module/CHANGELOG.md) ? [OxygenOS build notes](docs/OXYGENOS-MIGRATION.md)
