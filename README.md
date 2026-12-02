# OPCamera for OnePlus 6 / 6T

Build and install OxygenOS Camera 3.14.40 on Android 17 custom ROMs (SDK 37 only). Older Android releases are not supported.
Tested on OnePlus 6T running LineageOS 24 with Magisk. OnePlus 6 is
supported by the installer but still needs hardware validation. KernelSU
and APatch installation paths are implemented, but not yet tested on hardware.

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

For repeated local builds, create `.keys/local-build.json` with the
`signing_key` and `signing_password_file` paths, optional `signing_alias`,
and cached tool paths (`jdk`, `jadx`, `sdk`, `stock`, `cache`). Run
`python -m scripts.build_local` for an offline build with a unique ZIP
name. The profile is ignored by Git; never include key bytes or password
values. CI uses the normal `build.py` entry point.

## Install

Install the module ZIP through your root manager and reboot. APatch and
KernelSU require an enabled vendor-capable mounting metamodule. The installer
prints a reminder without assuming a specific metamodule layout. Unlike the
8T / 9R module, this port does not mount ODM files, so it does not need the
Magisk ODM OverlayFS fallback. The installer checks the supported device,
SDK 37, Snapdragon 845, bundled native library hashes and the 32-bit libui ABI.
The six bundled replacement libraries do not require matching ROM preimages;
only the supplied binaries and their effective mounts are hash-checked.
Other camera-stack dependencies still need to be compatible.
The installer reads the ARM32 GraphicBuffer ABI from the ROM's system and
vendor libui copies (when present), checks the audited Thumb layout and sized
destructor, and adjusts only the two EIS allocation instructions. It does not
replace libui or require its whole-file hash. Unknown layouts or conflicting
sizes are rejected. Reinstall after a ROM update that changes this ABI.
Startup checks verify the effective mounted files, APK and broker socket.
If the module reports an error, see `status.log` in its directory.

When upgrading from the development module `fajita_hal_ab`, installation
disables the old module and any queued update. Reboot to activate
`opcamera_6_6t`. Disable the new module before re-enabling the old one.
The APK is mounted as a regular system application at
`/system/app/OnePlusCamera/OnePlusCamera.apk`. It does not request the
privileged-app classification. Android registers it during boot; there
is no post-boot APK installation. The restricted identity broker is embedded
in the signed OnePlusCameraService APK and launched separately by the root
supervisor. Both mounted APK hashes and the camera package UID are checked
before starting. The normal Android service process has no root privileges.

When migrating from 1.0.0 or a development user-installed APK, uninstall
the old camera app once before installing the module (this resets its app
settings; photos and videos in shared storage are not removed). The
installer never uninstalls an app or clears its data automatically.
Subsequent system-module updates use the existing signing certificate.
ROM-bundled camera and service packages are detected by package name and
masked with systemless replacement directories on system, system_ext,
product and vendor. Shared or unsupported APK directories are rejected.
Remove any user-installed update first. Disabling the module removes its
mounts after reboot; ROM files are not changed. Android may reset app data
or reject a package if its ROM signing identity/shared UID differs.
Evolution X compatibility has been confirmed by a tester. DerpFest 17 has passed static ABI validation; physical testing is pending. Other ROMs require testing.

The module supplies camera-specific native fixes and an authenticated OEM
identity broker. The ROM retains its framework, cameraserver, system ABI
libraries, kernel drivers and device-specific calibration. SELinux remains
Enforcing. The original APK and all six native patch preimages match the
OnePlus 6 and 6T donor libraries. The installer was tested on OnePlus 6T
with Magisk; the initial UI41 payload was reproduced before the system-app
and camera-service changes. AAC
192 kb/s is enabled only for the exact verified ROM media profile.
APatch and KernelSU still require physical testing.

## GitHub releases

**Build OPCamera** uploads a ZIP to Actions for pushes to `main`, pull
requests and manual builds. These CI ZIPs use a temporary test certificate.

To prepare an official release, open **Actions -> Prepare OPCamera release ->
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

Magisk, APatch and KernelSU check the `updateJson` URL in the installed
module. It points to [`module/update.json`](module/update.json) in this
repository. Publishing a release as latest regenerates this feed from
the tagged `module.prop` and the release assets.

[Changelog](module/CHANGELOG.md) ? [OxygenOS build notes](docs/OXYGENOS-MIGRATION.md)
