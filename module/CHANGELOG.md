# Changelog

## Unreleased

Initial unified OnePlus 6 / 6T port.

- Match the 8T / 9R source layout, release preparation, update feed and build workflow.

### Added
- Support for enchilada and fajita in one Magisk module.
- Reproducible, hash-checked build from the official OxygenOS 11.1.2.2 OTA.
- Authenticated OEM identity broker and restricted native watermark transfer.
- Eight default capture modes with configurable preferred modes.
- System light/dark theme and circular gallery thumbnail.

### Fixed
- Unsupported preview callback buffer sizes, stretched preview on aspect/size and lens changes.
- Gallery review intent, gallery provider fallback and cold-start initialization.
- Rear portrait RTB configuration and missing Halide runtime compatibility.
- Front-video EIS GraphicBuffer ABI mismatch.
- MFNR corner-detector tail overread and face beauty OpenMP affinity abort.
- Native watermark generation and file delivery without JPEG recompression.

### Compatibility and limitations
- SELinux remains Enforcing; no framework, cameraserver or kernel modifications.
- OnePlus 6T application and HAL fixes verified on LineageOS 24. OnePlus 6 APK and all six native preimages verified against its stock OTA; physical testing pending.
- Rare preview stalls under rapid mode changes and intermittent MFNR metadata loss remain known issues. Experimental mode-switch blocking and queues are excluded.
- New unified installer requires a complete installation and reboot test.
