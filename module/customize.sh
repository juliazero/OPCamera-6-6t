#!/system/bin/sh
ui_print "OPCamera for OnePlus 6 / 6T"
[ "$BOOTMODE" = true ] || abort "Install from a booted Android system."
[ -n "$MAGISK_VER_CODE" ] || abort "This module requires Magisk."
. "$MODPATH/check-device.sh" || abort "Unsupported device or Android version."
sh "$MODPATH/check-native.sh" input || abort "Incompatible ROM camera libraries; no files installed."
set_perm_recursive "$MODPATH/system/vendor/lib" 0 0 0755 0644 u:object_r:vendor_file:s0
for f in service.sh boot-status.sh identity-supervisor.sh check-device.sh check-native.sh; do
  set_perm "$MODPATH/$f" 0 0 0700
 done
set_perm "$MODPATH/broker.jar" 0 0 0400
set_perm "$MODPATH/OnePlusCamera.apk" 0 0 0400
# Legacy QA module has identical native fixes; avoid loading two brokers after reboot.
for old in /data/adb/modules/fajita_hal_ab /data/adb/modules_update/fajita_hal_ab; do
  if [ -d "$old" ]; then touch "$old/disable" || abort "Cannot disable old test module"; fi
done
ui_print "Reboot to activate. Existing app data is retained."
