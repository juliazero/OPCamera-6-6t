# OxygenOS migration

The shared build uses the pinned official OnePlus 6 OxygenOS 11.1.2.2 full OTA, verified operation hashes and EXT4 file extraction. APK entries, per-class patches, resource patches and six vendor libraries are independently hash checked. The stock OnePlus 6T APK has the same SHA-256. All six native preimages were verified against OnePlus 6 stock. The installer accepts only matching ROM native inputs and the verified libui ABI.

Unlike the 8T / 9R port, this older APK uses a restricted privileged broker rather than replacing cameraserver or the Android framework. It is mounted as a regular system app in `/system/app/OnePlusCamera` (no additional privileged permissions). Patches are in patches/smali/OnePlusCamera, patches/smali/IdentityBroker, patches/native and patches/oxygenos/resources. The shared build and release lifecycle follows the 8T / 9R repository.
