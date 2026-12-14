# Module architecture

The universal ZIP selects exactly one compatible profile during installation.
The Android 15 and 17 profiles preserve their own ABI and native payloads.

| File | Responsibility |
| --- | --- |
| `installer/select-profile.sh` | Select and verify the profile before installation |
| `customize.sh` | Prepare the selected module, permissions and ROM-derived settings |
| `check-native.sh` | Validate bundled replacements and effective mounts |
| `check-libui.sh`, `eis-abi.sh` | Validate and adapt GraphicBuffer ABI without replacing libui |
| `boot-status.sh` | Validate mounts, APKs, SELinux and camera service registration |
| `identity-supervisor.sh` | Verify both APKs, package UID and authenticated identity worker |

## Manifests

- `payload-sha256.txt`: generated current payload paths and SHA-256 values.
- `SHA256SUMS.txt`: archive or selected profile checksum manifest.
- `app-native-hashes.txt`: Android 15 extracted JNI integrity manifest.

The dynamic EIS patch verifies the actual ABI and normalized replacement
bytes. The HFR shim and original CamX donor are pinned at build time.
Replaced ROM binaries are not required to match the donor. Startup avoids
redundant process namespace and HIDL probes that can prevent the broker from
starting. The broker's APK, UID and socket checks remain mandatory.
