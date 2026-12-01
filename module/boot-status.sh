#!/system/bin/sh
D=${0%/*}
LOG="$D/status.log"
: > "$LOG" || exit 1
status() {
  tmp="$D/.module.prop.status.$$"
  sed "s|^description=.*|description=$1|" "$D/module.prop" > "$tmp" && chmod 0644 "$tmp" && mv -f "$tmp" "$D/module.prop"
}
fail() { printf '%s\n' "FAIL: $*" >> "$LOG"; /system/bin/log -t OPCamera6 "ERROR: $*"; status '[X] Not working. Check status.log.'; exit 1; }
status '[?] Checking...'
. "$D/check-device.sh" || exit 1
[ ! -e "$D/disable" ] && [ ! -e "$D/remove" ] || exit 0
i=0
while [ "$(getprop sys.boot_completed)" != 1 ]; do
  [ "$i" -lt 90 ] || fail "Boot timeout"
  i=$((i+1))
  [ ! -e "$D/disable" ] && [ ! -e "$D/remove" ] || exit 0
  sleep 2
done

sh "$D/check-native.sh" output >> "$LOG" 2>&1 || fail 'Native compatibility check failed'
W=/data/vendor/camera/watermark
[ ! -L "$W" ] || fail 'Watermark path is symlink'
if [ ! -e "$W" ]; then
  mkdir "$W" && chown 0:1006 "$W" && chmod 0750 "$W" && chcon u:object_r:vendor_camera_data_file:s0 "$W" || fail 'Watermark directory setup failed'
fi
[ "$(stat -c '%u %g %a %F' "$W")" = '0 1006 750 directory' ] || fail 'Unexpected watermark directory ownership or permissions'
APK="$D/OnePlusCamera.apk"
sum=$(sha256sum "$APK") || fail 'APK missing'
[ "${sum%% *}" = @APK_SHA256@ ] || fail 'APK hash mismatch'
p=$(pm path --user 0 com.oneplus.camera 2>&1)
case "$p" in
  package:/data/app/*/base.apk) installed=${p#package:}; sum=$(sha256sum "$installed");;
  package:*) fail 'Conflicting system camera app; remove conflict manually';;
  *) sum='';;
esac
if [ "${sum%% *}" != @APK_SHA256@ ]; then
  size=$(stat -c %s "$APK") || fail 'APK stat failed'
  pm install -r --user 0 -S "$size" < "$APK" >> "$LOG" 2>&1 || fail 'APK install failed; check signing certificate'
fi
p=$(pm path --user 0 com.oneplus.camera 2>&1)
case "$p" in package:/data/app/*/base.apk) ;; *) fail 'Package not available';; esac
sum=$(sha256sum "${p#package:}") || fail 'Installed APK missing'
[ "${sum%% *}" = @APK_SHA256@ ] || fail 'Installed APK mismatch'
[ "$(getenforce)" = Enforcing ] || fail 'SELinux not enforcing'
count=$(dumpsys -t 5 media.camera 2>/dev/null | awk '/Number of camera devices:/{print $NF; exit}')
[ "$count" = 4 ] || fail "Expected 4 camera devices, found $count"
printf '%s\n' 'PASS: effective native payload, APK, SELinux, camera device count; starting broker' >> "$LOG"
status '[?] Starting identity broker...'
exec /system/bin/sh "$D/identity-supervisor.sh" >> "$LOG" 2>&1
