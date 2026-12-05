# Compatibility profiles

One source tree, independent compatibility targets. Android 17 is the default
release target; Android 15 / kernel 4.9 is experimental. Do not select a target
based on the nearest SDK or kernel version.

| Dimension | Android 15 / 4.9 | Android 17 |
| --- | --- | --- |
| Common camera and service | Same donor and patches | Same |
| DEX overlay | API 35 (idle drain, HFR) | None |
| JNI packaging | 22 explicit ARM64 libraries | APK packaging |
| GraphicBuffer | Legacy 160-byte verified layout plus modern layouts | Modern layouts |
| Runtime kernel gate | 4.9 | Unchanged SDK 37 policy; tested on 4.19 |
| RTB policy | Stock property context required | Vendor property patches |
| HFR timestamp shim | ARM32, pinned CamX donor | Not enabled |
| Root-manager update feed | update-android15.json | update.json |

## Directory layout

- `patches/common/smali/`: grouped by APK, DEX and feature (camera, startup,
  capture, pro, UI, gallery, watermark, API). Each DEX retains a single ordered
  metadata manifest with preimage/output hashes.
- `patches/common/oxygenos/`: resource and service manifest patches.
- `patches/common/native/`: shared donor adaptation.
- `patches/android/35/`: Android-specific DEX overlays, applied after the
  common layer and checked against its exact output.
- `patches/rom/rtb-vendor/`: ROM-policy-specific native patches, independent of SDK.
- `native/hfr/`: legacy CamX timestamp shim source and ABI headers.
- `profiles/*.json`: build composition, not copies of whole APK catalogs.
- `profiles/module-overlays/`: validated profile-specific installer and ABI
  files. Unchanged runtime scripts, version and release metadata remain in
  `module/`. Native allowlists are generated from the resolved configuration.

The build validates each intermediate DEX and each native preimage.
Both profiles use one signing configuration and one stock cache.

## Adding Android 16 (SDK 36)

1. Audit GraphicBuffer, native library loading, RTB policy and camera HAL on
   the intended ROM and kernel; do not infer them from SDK alone.
2. Add only needed SDK-specific DEX patches under `patches/android/36/`.
   Record exact input/output hashes and preserve the common DEX.
3. Add a profile JSON with its explicit native policy, runtime gate, JNI and
   HFR decisions. Reuse an existing overlay only if its runtime checks match.
   Keep the release flag false until validated and assign a distinct update feed,
   name and version suffix.
4. Add installer and profile isolation tests; compare package payloads and
   verify on hardware (camera startup, app handoff, photo, portrait, night,
   panorama, video and HFR). Enable distribution only after validation.

If a common DEX changes, rebase dependent overlays and regenerate their
metadata hashes. The build rejects stale layers rather than applying a fuzzy patch.
