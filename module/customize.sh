#!/system/bin/sh
[ "$BOOTMODE" = true ] || abort "! Install from the root manager app, not recovery."
. "$MODPATH/check-device.sh" || abort "! OnePlus 6 / 6T, Snapdragon 845, Android 17 (SDK 37) only."
if [ "$KSU" = true ]; then
    manager=kernelsu
elif [ "$APATCH" = true ]; then
    manager=apatch
elif [ -n "$MAGISK_VER_CODE" ]; then
    manager=magisk
else
    abort "! Unsupported root manager."
fi
version=$(sed -n 's/^version=//p' "$MODPATH/module.prop")
ui_print "- OPCamera $version / $device / $manager"
case "$manager" in
    apatch|kernelsu)
        ui_print "! An enabled vendor-capable mounting metamodule is required."
        ui_print "- Mount compatibility will be checked after reboot."
        ;;
esac
[ "$device" != enchilada ] || ui_print "! OnePlus 6: physical testing pending."
# Check the payload and the effective original/previous known port libraries.
sh "$MODPATH/check-native.sh" input || abort "! Incompatible ROM camera libraries; no files installed."
# Refuse a different system camera package rather than removing ROM apps.
p=$(pm path --user 0 com.oneplus.camera 2>/dev/null)
case "$p" in
    package:/data/app/*/base.apk|'') ;;
    package:*) abort "! Conflicting system camera app; remove the conflict before installing." ;;
esac
# Adapt the actual ROM profile, never redistribute a device dump.
sh "$MODPATH/stage-aac-profiles.sh" /vendor "$MODPATH/system/vendor" || abort "! AAC profile staging failed."
set_perm_recursive "$MODPATH" 0 0 0755 0644
for path in vendor vendor/lib vendor/lib/camera vendor/lib/camera/components; do
    [ ! -d "$MODPATH/system/$path" ] || set_perm "$MODPATH/system/$path" 0 0 0755 u:object_r:vendor_file:s0
done
set_perm "$MODPATH/system/vendor/lib/hw" 0 0 0755 u:object_r:vendor_hal_file:s0
while read -r path expected accepted; do
    [ -n "$path" ] || continue
    case "$path" in vendor/lib/*) ;; *) abort "! Unexpected native payload path: $path" ;; esac
    set_perm "$MODPATH/system/$path" 0 0 0644 u:object_r:vendor_file:s0
done < "$MODPATH/blob-allowed-hashes.txt"
if [ -d "$MODPATH/system/vendor/etc" ]; then
    set_perm "$MODPATH/system/vendor/etc" 0 0 0755 u:object_r:vendor_configs_file:s0
    set_perm "$MODPATH/system/vendor/etc/media_profiles_vendor.xml" 0 0 0644 u:object_r:vendor_configs_file:s0
fi
printf '%s
' "$manager" > "$MODPATH/root-manager"
set_perm "$MODPATH/root-manager" 0 0 0644
for f in service.sh boot-status.sh identity-supervisor.sh check-device.sh check-native.sh stage-aac-profiles.sh migrate-module-id.sh; do
    set_perm "$MODPATH/$f" 0 0 0755
done
set_perm "$MODPATH/broker.jar" 0 0 0400
set_perm "$MODPATH/OnePlusCamera.apk" 0 0 0400
# Perform migration last, after compatibility and payload validation.
sh "$MODPATH/migrate-module-id.sh" /data/adb || abort "! Could not disable previous OPCamera module."
ui_print "- Installation complete. Reboot. Existing app data is retained."
