# Validation

Device: OnePlus 6T, LineageOS 24, Magisk, SELinux Enforcing.

## Reproducible payload

The initial source build reproduces UI41: all 3364 unsigned APK ZIP entries,
all five modified DEX files, the six native payload libraries and the three
broker DEX entries match the verified reference. APK signatures may differ
between QA, local, CI and release builds. The correct signing certificate is
required for in-place upgrades.

## Runtime

- Full module installed with Magisk, verified effective native payload and
  AAC profile, installed APK, four or more camera devices and Enforcing.
- Initial boot-time APK update returned a transient Package Manager Binder
  failure. Installation of the same signed APK succeeded after boot; the
  subsequent reboot reported `[OK] Working` and the broker socket was active.
- Bounded retry for that transient error is included in source; the retry
  path has not yet been reproduced on the physical device.
- Session-handoff and stale-configuration fixes were tested with rapid mode
  transitions on 6T. Charged-device 1080p60 sample averaged 59.68 fps. Low
  battery protection may reduce throughput; protective limits remain intact.

## Pending

- OnePlus 6 hardware validation; APatch and KernelSU installation and boot.
- Full regression of every mode after packaging, including landscape.
- Intermittent upstream MFNR metadata loss remains a possible issue.
- Portrait digital zoom is not exposed: the portrait pipeline did not apply
  the requested crop consistently. No experimental zoom or HAL changes for
  that feature are included.
