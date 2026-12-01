# Validation

Device: OnePlus 6T, LineageOS 24, Magisk, SELinux Enforcing. The application and six native baseline patches have been tested on the physical 6T. OnePlus 6 stock input compatibility is verified, not hardware operation. New unified packaging still needs install/boot validation.

Known limitations: rare HAL deadlock when changing modes quickly; an experimental CamX flush predicate fix is being tested separately and is not included in this baseline. The native watermark path is accepted; occasional upstream MFNR metadata loss was observed. Gallery thumbnail testing is in progress. No experimental UI gesture blocking or queuing is included.
