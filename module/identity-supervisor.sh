#!/system/bin/sh
# Fajita identity supervisor; fixed package and exact signed APK allowlist.
umask 077
D=${0%/*}
STATE="$D/state"
mkdir -p "$STATE" || exit 1
chmod 0700 "$STATE" || exit 1
exec 3>"$STATE/lock"
flock -n 3 3>&3 || exit 1
MARK="$STATE/lease"
SERVICE_APK=/system/app/OnePlusCameraService/OnePlusCameraService.apk
export CLASSPATH="$SERVICE_APK"
verify_service() {
  [ -f "$SERVICE_APK" ] || return 1
  sum=$(sha256sum "$SERVICE_APK") || return 1
  [ "${sum%% *}" = @SERVICE_APK_SHA256@ ] || return 1
  [ "$(/system/bin/cmd package path --user 0 com.oneplus.camera.service 2>/dev/null)" = "package:$SERVICE_APK" ] || return 1
  /system/bin/cmd package list packages -s --user 0 com.oneplus.camera.service 2>/dev/null | grep -qx 'package:com.oneplus.camera.service'
}
worker=""
recover() {
  [ ! -e "$MARK" ] && return 0
  verify_service || return 1
  timeout -k 1 4 app_process /system/bin IdentityBroker --recover "$MARK" >/dev/null 2>&1 || return 1
  [ ! -e "$MARK" ]
}
stop() {
  trap '' TERM INT HUP
  if [ -n "$worker" ]; then kill "$worker" 2>/dev/null; wait "$worker" 2>/dev/null; fi
  recover
  exit 0
}
trap stop TERM INT HUP
. "$D/check-device.sh" || exit 1
while [ ! -e "$D/disable" ] && [ ! -e "$D/remove" ] && [ ! -e "$D/skip_mount" ]; do
  if ! recover; then log -t FajitaIdentitySupervisor 'Recovery pending'; sleep 2; continue; fi
  [ "$(getprop sys.boot_completed)" = 1 ] || { sleep 2; continue; }
  p=$(/system/bin/cmd package path --user 0 com.oneplus.camera 2>/dev/null)
  [ "$p" = "package:/system/app/OnePlusCamera/OnePlusCamera.apk" ] || { log -t FajitaIdentitySupervisor "Package path mismatch: $p"; sleep 5; continue; }
  /system/bin/cmd package list packages -s --user 0 com.oneplus.camera 2>/dev/null | grep -qx 'package:com.oneplus.camera' || { log -t FajitaIdentitySupervisor "System package check failed"; sleep 5; continue; }
  apk=${p#package:}
  [ -f "$apk" ] || { sleep 5; continue; }
  sum=$(sha256sum "$apk")
  [ "${sum%% *}" = @APK_SHA256@ ] || { log -t FajitaIdentitySupervisor 'APK verification failed'; sleep 10; continue; }
  entry=$(/system/bin/cmd package list packages --user 0 -U com.oneplus.camera 2>/dev/null | grep -E '^package:com\.oneplus\.camera uid:[0-9]+$')
  case "$entry" in 'package:com.oneplus.camera uid:'*) ;; *) log -t FajitaIdentitySupervisor "Package UID unavailable"; sleep 5; continue;; esac
  uid=${entry##*:}
  case "$uid" in ''|*[!0-9]*) sleep 5; continue;; esac
  [ "$(/system/bin/cmd package list packages --user 0 --uid "$uid" -U 2>/dev/null)" = "$entry" ] || { log -t FajitaIdentitySupervisor 'UID ownership mismatch'; sleep 5; continue; }
  [ "$(/system/bin/cmd package path --user 0 com.oneplus.camera 2>/dev/null)" = "$p" ] || continue
  verify_service || { log -t FajitaIdentitySupervisor "Service APK verification failed"; sleep 5; continue; }
  log -t FajitaIdentitySupervisor "Verified camera and service APKs; UID $uid"
  app_process /system/bin --nice-name=fajita-identity-worker IdentityBroker "$uid" "$MARK" "$apk" 3>&- >/dev/null 2>&1 &
  worker=$!
  i=0
  while kill -0 "$worker" 2>/dev/null && [ "$i" -lt 10 ]; do
    grep -q ' @opcamera.fajita.identity.v5$' /proc/net/unix && break
    sleep 1
    i=$((i+1))
  done
  if kill -0 "$worker" 2>/dev/null && grep -q ' @opcamera.fajita.identity.v5$' /proc/net/unix; then
    tmp="$D/.module.prop.status.$$"
    sed 's|^description=.*|description=[OK] Working|' "$D/module.prop" > "$tmp" && chmod 0644 "$tmp" && mv -f "$tmp" "$D/module.prop"
    printf '%s\n' 'Broker listening on verified socket' >> "$D/status.log"
  fi
  wait "$worker"
  code=$?
  worker=""
  log -t FajitaIdentitySupervisor "Worker exited $code"
  tmp="$D/.module.prop.status.$$"
  sed 's|^description=.*|description=[?] Restarting identity broker...|' "$D/module.prop" > "$tmp" && chmod 0644 "$tmp" && mv -f "$tmp" "$D/module.prop"
  recover || log -t FajitaIdentitySupervisor 'Recovery pending'
  sleep 1
done
recover
