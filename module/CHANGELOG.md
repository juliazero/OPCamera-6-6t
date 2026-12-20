# Changelog

## 1.1.2 — 2026-12-20

- Generate release changelogs automatically from commits. ([6f6dd46](https://github.com/juliazero/OPCamera-6-6t/commit/6f6dd463be32c82d8400b005dd009f27152dfa17))
- Polish Pro controls, histogram, timelapse zoom and Lens transitions. ([7c8c340](https://github.com/juliazero/OPCamera-6-6t/commit/7c8c3406b47a0a04b55d2573424fcd218e6899ba))
- Reconcile preview state after camera switches and explicit stops. ([462f83e](https://github.com/juliazero/OPCamera-6-6t/commit/462f83e39f4b9e4a0a9de32adc3573c4bd2a8233))
- Modernize camera shortcuts with adaptive Material You icons. ([d098f04](https://github.com/juliazero/OPCamera-6-6t/commit/d098f040a666bc11fbb3b1090b683075d28f245e))

## 1.1.1 — 2026-12-17

- Restore Google Lens integration through the installed Lens app, with an updated monochrome icon, animated photo-mode visibility, and automatic hiding when the required Google apps are unavailable.
- Align the panorama tutorial text with the preview and its focus circle with the shutter button.
- Rotate the zoom preset labels with the camera orientation.

## 1.1.0 — 2026-12-14

- Restore camera startup compatibility on Android 15 and 17 by removing redundant runtime checks; retain payload integrity, mount verification and identity broker authentication. ([62442cb](https://github.com/juliazero/OPCamera-6-6t/commit/62442cbfe312659c516ef22751b30862764cf269))
- Simplify payload checksum manifests and align version selection with the 8T / 9R project. ([62442cb](https://github.com/juliazero/OPCamera-6-6t/commit/62442cbfe312659c516ef22751b30862764cf269))
- Migrate CI and release builds to Ubuntu 26.04, with cross-platform HFR compilation. ([003e9a9](https://github.com/juliazero/OPCamera-6-6t/commit/003e9a9bbb662efc1cf2115ba71242de645b9199))
- Align module and release documentation. ([2ec3d9f](https://github.com/juliazero/OPCamera-6-6t/commit/2ec3d9fa05829a5733340041a721fa2a7feb6a1b))
- Fix Linux HFR build verification using the host-specific checksum of the equivalent ELF. ([d0626b7](https://github.com/juliazero/OPCamera-6-6t/commit/d0626b77382eaa318ccf5eefe521c60ff9803af6))

## 1.0.5 — 2026-12-13

- Fix boot-time process discovery failures that prevented the camera from starting.
- Improved camera startup checks, including HAL responsiveness, process mount views and identity broker readiness.
- Improved module status reporting.
- Simplified installer output and clarified installation instructions.

## 1.0.4 — 2026-12-06

- Ship a single universal ZIP and root-manager update feed for Android 15 / kernel 4.9 (experimental) and Android 17 / kernel 4.19. Select the compatible payload during installation.

- Add Android 15 legacy GraphicBuffer and JNI compatibility and correct HFR timestamp batches for 240/480 fps slow motion. Tested on crDroid 11.12 on OnePlus 6T.

- Recover stale OEM camera identity after other camera apps release CameraService.

- Complete Polish translations for QR, barcode and document detection hints.

- Fix corrupted Polish characters in the camera startup failure message and GitHub issue link.

- Match the portrait processing ring to the current shutter geometry and newer OxygenOS style. Preserve the localized Camera app label instead of the ROM branding overlay.

- Restore low-light Night mode suggestions when the original Qualcomm result tag is missing, using supported low-light metadata and debouncing. Preserve native detection when available.

## 1.0.3 — 2026-12-04

- Confirm compatibility with DerpFest 17 on OnePlus 6T using APatch.

- Prefer OxygenOS Gallery when available; fall back to the system gallery review action and then the standard viewer. Preserve secure camera handling.

- Avoid dumping the legacy camera HAL during boot: a closed dumpsys pipe can terminate the provider with SIGPIPE. Check Binder registration instead; the app validates the complete camera list.

- Show a delayed initialization message after 1.5 seconds while the camera list is pending. After 30 seconds, display a failure message and an offline QR code and clickable link to GitHub Issues.
- Use a dedicated authenticated broker socket label on APatch and KernelSU while preserving SELinux Enforcing (KernelSU hardware testing pending).

## 1.0.2 — 2026-12-02

- Stop requiring matching hashes of ROM files that are fully replaced by bundled camera libraries, including libhalide_hexagon_host.so. Preserve build-time input checks, payload integrity and post-boot mount verification.

- Improve Android 17 ROM compatibility by detecting the GraphicBuffer ABI during installation and adapting both EIS allocation sites.
- Remove whole-file libui hash requirements without replacing system libraries. Reject unsupported layouts or mismatched system/vendor allocation sizes.
- Evolution X compatibility confirmed by a tester; DerpFest 17 passes static ABI validation (device testing pending).

## 1.0.1 — 2026-12-02

### Important: upgrading from 1.0.0

- **Uninstall the old user-installed OPCamera app before installing this version.** This is a one-time migration to a system app. App settings will reset; photos and videos in shared storage are retained.
- ROM-bundled OPCamera and OnePlusCameraService are detected by package name and replaced systemlessly where supported. Remove any installed user update first.


- Recover automatically from delayed camera-provider and identity-broker readiness at startup, using nonblocking enumeration retries.

- Embed the identity broker and its verified DEX dependencies in OnePlusCameraService.apk; retain a separate root worker, validate the service APK before execution and remove the standalone JAR.

- Port the stock OnePlusCameraService 2.4.3 as a separate regular system app with a signature-protected, UID-authenticated capability interface. Use window-local normal maximum brightness for screen flash; OEM-specific direct hardware operations remain unsupported.

- Mount OPCamera as a regular system app instead of installing an APK into /data/app after boot. Preserve the authenticated identity broker, verify system package registration and mounted APK hash, and avoid additional privileged-app permissions.
- Never uninstall packages or clear app data automatically.
- Restore battery-temperature monitoring through the camera service and public Android API.
- Show the HDR control by default; retain the user setting to hide it.
- Use explicit Package Manager commands for broker package and unique UID verification. Add an offline local build profile helper.

## 1.0.0 — 2026-12-01

Initial unified OnePlus 6 / 6T port.

### Added
- Shared source layout, release preparation, update feed and CI workflow matching OPCamera for 8T / 9R.
- Hash-checked build from the official OxygenOS 11.1.2.2 OTA, with no bundled donor binaries in the repository.
- Magisk, KernelSU and APatch installer paths; mount verification after reboot.
- Restricted OEM identity broker and native watermark transfer.
- Eight configurable capture modes, system theme, circular gallery thumbnail and modernized control layout.
- Rear photo/video 1x / 2x zoom presets, tap-to-open zoom dial and automatic dial dismissal.
- PRO dial gesture ownership, automatic dismissal and compact Auto labels.
- 192 kb/s AAC recording cap on the verified ROM media profile.

### Fixed
- Unsupported preview buffers, stretched preview on aspect/size and lens changes, and stale preview frames.
- Camera session handoff and stale configuration requests during rapid mode changes, including panorama.
- Gallery review intent, gallery provider fallback and cold-start initialization.
- Rear portrait RTB configuration and missing Halide runtime compatibility.
- Front-video EIS GraphicBuffer ABI mismatch, MFNR corner-detector tail overread and face beauty OpenMP affinity abort.
- Native watermark generation and file delivery without JPEG recompression.
- PRO tap dismissal without touch AF/AE, dial alignment, top control styling and switch-camera ripple removal.

### Compatibility and limitations
- SELinux remains Enforcing; no framework, cameraserver or kernel modifications.
- Tested on OnePlus 6T running LineageOS 24 with Magisk. OnePlus 6 stock input compatibility verified; physical testing pending.
- APatch and KernelSU support is implemented but requires hardware validation.
- Portrait zoom and the experimental preview transitions are not included.
