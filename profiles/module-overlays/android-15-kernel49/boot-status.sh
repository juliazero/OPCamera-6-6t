#!/system/bin/sh
D=${0%/*}
LOG="$D/status.log"
: > "$LOG" || exit 1
status() {
  tmp="$D/.module.prop.status.$$"
  sed "s|^description=.*|description=$1|" "$D/module.prop" > "$tmp" && chmod 0644 "$tmp" && mv -f "$tmp" "$D/module.prop"
}
fail() { printf '%s\n' "FAIL: $*" >> "$LOG"; /system/bin/log -t OPCamera6 "ERROR: $*"; status '[✗] Not working. Check status.log.'; exit 1; }
status '[?] Checking...'
. "$D/check-device.sh" || fail "Unsupported device or compatibility profile"
[ ! -e "$D/disable" ] && [ ! -e "$D/remove" ] && [ ! -e "$D/skip_mount" ] || exit 0
i=0
while [ "$(getprop sys.boot_completed)" != 1 ]; do
  [ "$i" -lt 90 ] || fail "Boot timeout"
  i=$((i+1))
  [ ! -e "$D/disable" ] && [ ! -e "$D/remove" ] && [ ! -e "$D/skip_mount" ] || exit 0
  sleep 2
done

printf '%s\n' "Compatibility: $compat_profile / RTB $rtb_profile" >> "$LOG"
sh "$D/check-native.sh" output >> "$LOG" 2>&1 || fail 'Native compatibility check failed; check mount provider'
sh "$D/check-app-native.sh" output >> "$LOG" 2>&1 || fail "Camera native library mount mismatch"
profile="$D/system/vendor/etc/media_profiles_vendor.xml"
if [ -f "$profile" ]; then
    cmp -s "$profile" /vendor/etc/media_profiles_vendor.xml || fail 'AAC profile mount mismatch'
fi
W=/data/vendor/camera/watermark
[ ! -L "$W" ] || fail 'Watermark path is symlink'
if [ ! -e "$W" ]; then
  mkdir "$W" && chown 0:1006 "$W" && chmod 0750 "$W" && chcon u:object_r:vendor_camera_data_file:s0 "$W" || fail 'Watermark directory setup failed'
fi
[ "$(stat -c '%u %g %a %F' "$W")" = '0 1006 750 directory' ] || fail 'Unexpected watermark directory ownership or permissions'
APK=/system/app/OnePlusCamera/OnePlusCamera.apk
[ -f "$APK" ] || fail 'System camera APK not mounted'
sum=$(sha256sum "$APK") || fail 'System APK missing'
if [ "${sum%% *}" != @APK_SHA256@ ]; then
    staged=$(sha256sum "$D/system/app/OnePlusCamera/OnePlusCamera.apk" 2>/dev/null)
    printf '%s\n' "Expected APK SHA-256: @APK_SHA256@" \
        "Mounted APK SHA-256: ${sum%% *}" \
        "Staged APK SHA-256: ${staged%% *}" >> "$LOG"
    fail 'System APK hash mismatch'
fi
p=$(pm path --user 0 com.oneplus.camera 2>&1)
[ "$p" = "package:$APK" ] || fail 'System camera package unavailable or shadowed by a data app'
/system/bin/cmd package list packages -s --user 0 com.oneplus.camera | grep -qx 'package:com.oneplus.camera' || fail 'Camera is not registered as a system app'
SERVICE_APK=/system/app/OnePlusCameraService/OnePlusCameraService.apk
sum=$(sha256sum "$SERVICE_APK") || fail 'Camera service APK not mounted'
[ "${sum%% *}" = @SERVICE_APK_SHA256@ ] || fail 'Camera service APK hash mismatch'
[ "$(/system/bin/cmd package path --user 0 com.oneplus.camera.service 2>/dev/null)" = "package:$SERVICE_APK" ] || fail 'Camera service package unavailable or shadowed'
/system/bin/cmd package list packages -s --user 0 com.oneplus.camera.service | grep -qx 'package:com.oneplus.camera.service' || fail 'Camera service not registered as a system app'
# Verify all masked ROM directories are actually free of their original APKs.
if [ -f "$D/rom-camera-replacements.txt" ]; then
    while IFS= read -r dir; do
        for old in "$dir"/*.apk; do
            [ ! -f "$old" ] && continue
            case "$old" in "$APK"|"$SERVICE_APK") continue ;; esac
            fail "ROM camera replacement failed: $old"
        done
    done < "$D/rom-camera-replacements.txt"
fi
[ "$(getenforce)" = Enforcing ] || fail 'SELinux not enforcing'
# Never dump the camera HAL during boot. A prematurely closed dumpsys pipe
# can deliver SIGPIPE to the legacy HIDL provider. Camera IDs and readiness
# are checked by the application before publishing its camera list.
i=0
while [ "$(service check media.camera 2>/dev/null)" != 'Service media.camera: found' ]; do
    [ "$i" -lt 15 ] || fail 'Camera service unavailable'
    sleep 2
    i=$((i+1))
done
printf '%s\n' 'PASS: effective native payload, APK, SELinux, camera Binder service registered; starting broker; app verifies camera IDs' >> "$LOG"
sh "$D/check-runtime.sh" >> "$LOG" 2>&1 || fail "Camera runtime readiness check failed"
status '[?] Checking...'
exec /system/bin/sh "$D/identity-supervisor.sh" >> "$LOG" 2>&1
