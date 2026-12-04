# Compatibility profiles

Keep the common OEM adaptation independent of Android and kernel profiles.
This branch deliberately builds only SDK 35 / kernel 4.9. Main remains
the Android 17 baseline. Unvalidated combinations must be rejected,
not silently assigned to an adjacent profile.

| Dimension | Android 15 / 4.9 experiment | Android 17 baseline |
| --- | --- | --- |
| Common camera DEX | shared, pinned OEM adaptation | shared |
| Android overlay | classes32/android-35: HFR preview, idle session drain, portrait wait | none |
| JNI packaging | explicit 22 ARM64 libraries | existing main packaging |
| GraphicBuffer | verified 160-byte legacy layout, exact EIS relocation | verified modern layouts |
| Kernel | require 4.9 | existing main; tested 4.19 ROMs |
| RTB | original HAL, require stock property camera_prop | vendor property patch |

The SDK 35 overlay is applied after the common smali layer. The builder
assembles and verifies the intermediate DEX and final DEX against their
existing hashes. The property profile is a separate ROM-policy condition;
neither a kernel version nor an Android version proves RTB permissions.
The temporary one-second portrait wait is kept to preserve the tested APK;
its independent benefit was not demonstrated.

Future Android SDK 36/37 and kernel combinations require their own
validated profile, fixture and device regression before enablement.
No changes to main, no automatic publication.
