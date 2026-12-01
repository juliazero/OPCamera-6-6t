# Changelog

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
