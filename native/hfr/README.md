# HFR timestamp compatibility shim

This ARM32 camera HAL forwarding layer is specific to the pinned OxygenOS
11.1.2.2 CamX donor. It preserves HMI and ChiEntry, delegates to the original HAL,
and normalizes matching HFR capture-result timestamps to the actual shutter
timestamp of the same frame. Nonmatching timestamps and non-HFR captures are
left unchanged.

The hardware ABI declarations in include/hardware are from AOSP libhardware
android-11.0.0_r48. The metadata declarations under include/system and
cutils/compiler.h are AOSP camera metadata declarations (Apache-2.0; original
copyright headers retained). Minimal opaque-type compatibility headers are
provided for declarations not used by the shim.

Build with Android NDK r29, LLVM ARMv7 API 29. Generated shared objects and
proprietary OxygenOS inputs are not committed.

Windows and Linux NDK r29 builds have separately pinned whole-file hashes.
The verified Linux ELF has the same program headers and loadable bytes as the
hardware-tested Windows ELF, except the ELF section-table offset. The
non-allocated compiler comment differs; no executable code or runtime data
changes. The generated payload manifest uses the exact host-specific hash.
