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
- Version 1.0.0 used a data app and encountered an incompatible test
  signing certificate on upgrade. The system-app migration removes the
  post-boot Package Manager installation entirely. An existing user APK
  must be removed manually before the first system-module installation.
- System-app package installed and upgraded on 6T with Magisk; `pm path`
  resolves to `/system/app/OnePlusCamera/OnePlusCamera.apk` and package
  flags include SYSTEM (not PRIVILEGED). Exact signed APK verified;
  broker authenticated its unique UID and listened on the expected socket.
  The rear camera opened with an ACTIVE capture session. Executable native
  library mappings originate in the APK, so no duplicate library payload
  is required. SELinux remains Enforcing. Full mode regression pending.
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

## Camera service compatibility trial

Stock service 2.4.3 has identical SHA-256 on OnePlus 6 and 6T. The
compatibility APK removes shared system UID, boot receiver, MDM and package
management exports. Its only exported service is signature protected and
checks the actual Messenger sender UID, unique package and signature.
Unsupported OEM hardware operations are not dispatched; the camera uses
window-local brightness for screen flash. Broker remains a separate root
worker. The priv-app trial prevented socket connection (Permission denied);
both packages are therefore mounted in /system/app. Magisk reboot checks
passed and the broker is listening. Camera runtime regression with the
final packaging and actual screen flash test remain pending.

The embedded-broker trial adds the three verified broker DEX entries to
the signed service APK. Both package hashes are checked before root worker
launch; recovery also verifies the service APK. R3 built and signed with
18 automated tests passing. All broker DEX entries match R2 byte-for-byte;
no duplicate class definitions in the service APK. Installed via Magisk
on 6T: boot checks passed, broker socket listening, root worker CLASSPATH
confirmed as the mounted service APK, SELinux Enforcing. Camera launched
with an ACTIVE rear-camera session and separate unprivileged service process.
Full capture-mode and watermark regression remains pending.

R4 front-session experiment: R3 reproduced provider SIGPIPE during front
Video-to-Photo reconfiguration, with camera activity destroyed but broker
remaining alive. R4 uses explicit session close on front mode changes only;
rear deferred handoff remains unchanged. Build and Magisk boot validated;
repeat front mode transitions and capture regression pending.

R7 startup: replace five blocking enumeration retries with Handler-based
retry (500 ms, then 2 s), cancel callbacks on deinitialization, and wait
for an authenticated, side-effect-free broker response and stable expected
camera count before publishing the initial list. R5 exposed a boot-time
provider restart before broker readiness; R6 exposed an invalid OEM Log.i
call on the empty-list path, corrected in R7. Physical Magisk cold boot:
12 retry messages, same app PID throughout, four cameras enumerated after
about 9 seconds, ACTIVE camera 0 and first preview frame received. No
Java crash in this run. Repeated cold boot and other root managers pending.

R8: authenticated Messenger battery temperature request/reply, public
sticky battery broadcast fallback, preserve 45 C flash cutoff. Device
reported 31.8 C matching dumpsys battery; repeated IPC replies observed.
R9: action group suppresses drawing and touch for 120 ms after changes
to visible membership, retaining final spacing without intermediate
layouts. Build, signed payload, boot and Photo/Video switching checked;
visual animation quality and actual flash thermal cutoff remain pending.

R10: remove R9 whole-bar blanking. Reference 8T OOS11PrimaryActionPanelImpl
uses direct per-item VISIBLE/GONE changes, not a visibility animation.
Keep existing 6T coordinates until the mode-transition handles release;
then perform one layout pass. No fixed blanking interval; pending layout
callbacks are cancelled on detach. Physical build/boot and Photo/Video
smoke tests performed; visual equivalence with 8T remains unverified.

R9 and R10 rejected after user visual testing; reverted both action-bar
experiments to R8, retaining service thermal and startup changes.

R12: detect ROM camera/service APK directories via exact package-name
lookup, generate root-manager REPLACE entries, preserve masks on verified
module upgrades, reject data APKs and shared/unsupported directories.
19 tests passed, including simulated Evolution X paths and other paths,
Magisk/APatch/KernelSU upgrade plans. Normal Magisk upgrade on LineageOS
6T installed successfully. Actual ROM-bundled replacement, changed
signing identities and APatch/KernelSU mounts still require hardware QA.
