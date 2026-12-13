#!/system/bin/sh
# Fajita identity supervisor; fixed package and exact signed APK allowlist.
umask 077
D=${0%/*}
broker_status() {
  tmp="$D/.module.prop.status.$$"
  sed "s|^description=.*|description=$1|" "$D/module.prop" > "$tmp" && chmod 0644 "$tmp" && mv -f "$tmp" "$D/module.prop"
}
broker_failed() {
  printf '%s\n' "FAIL: $*" >> "$D/status.log"
  broker_status '[✗] Not working. Check status.log.'
}
on_exit() {
  [ -e "$D/disable" ] || [ -e "$D/remove" ] || [ -e "$D/skip_mount" ] || broker_failed "Identity supervisor exited"
}
STATE="$D/state"
mkdir -p "$STATE" || { broker_failed "Identity state directory unavailable"; exit 1; }
chmod 0700 "$STATE" || { broker_failed "Identity state permissions failed"; exit 1; }
exec 3>"$STATE/lock"
flock -n 3 3>&3 || exit 1
trap on_exit EXIT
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
  trap - EXIT
  exit 0
}
trap stop TERM INT HUP
. "$D/check-device.sh" || exit 1
# APatch and KernelSU use the dedicated socket type and the authenticated
# camera UID's MCS categories. Do not grant access to the root daemon domain.
case "$(cat "$D/root-manager" 2>/dev/null)" in
  apatch|kernelsu)
    manager=$(cat "$D/root-manager")
    context=$(tr -d '\000' < "/proc/$$/attr/current")
    case "$manager:$context" in
      apatch:u:r:magisk:s0) domain=magisk ;;
      kernelsu:u:r:ksu:s0) domain=ksu ;;
      kernelsu:u:r:su:s0) domain=su ;;
      *) log -t FajitaIdentitySupervisor "Unsupported broker domain: $context"; exit 1 ;;
    esac
    rules="$STATE/socket-policy.rule"
    {
      printf '%s\n' 'type opcamera_broker_socket'
      printf 'allow %s opcamera_broker_socket unix_stream_socket { create bind listen accept read write getattr getopt setopt shutdown ioctl }\n' "$domain"
      printf 'allow %s self process setsockcreate\n' "$domain"
      printf '%s\n' 'allow untrusted_app_27 opcamera_broker_socket unix_stream_socket connectto'
    } > "$rules" || exit 1
    case "$manager" in
      apatch)
        policy=/data/adb/ap/bin/magiskpolicy
        [ -x "$policy" ] && "$policy" --live --apply "$rules" || exit 1
        ;;
      kernelsu)
        [ -x /data/adb/ksud ] && /data/adb/ksud sepolicy apply "$rules" || {
          log -t FajitaIdentitySupervisor 'KernelSU socket policy failed'; exit 1;
        }
        ;;
    esac
    export OPCAMERA_SOCKET_LABEL=mcs
    ;;
esac
while [ ! -e "$D/disable" ] && [ ! -e "$D/remove" ] && [ ! -e "$D/skip_mount" ]; do
  if ! recover; then broker_failed "Identity recovery pending"; sleep 2; continue; fi
  [ "$(getprop sys.boot_completed)" = 1 ] || { sleep 2; continue; }
  p=$(/system/bin/cmd package path --user 0 com.oneplus.camera 2>/dev/null)
  [ "$p" = "package:/system/app/OnePlusCamera/OnePlusCamera.apk" ] || { broker_failed "Package path mismatch: $p"; sleep 5; continue; }
  /system/bin/cmd package list packages -s --user 0 com.oneplus.camera 2>/dev/null | grep -qx 'package:com.oneplus.camera' || { broker_failed "System package check failed"; sleep 5; continue; }
  apk=${p#package:}
  [ -f "$apk" ] || { broker_failed "Camera APK unavailable"; sleep 5; continue; }
  sum=$(sha256sum "$apk")
  [ "${sum%% *}" = @APK_SHA256@ ] || { broker_failed "APK verification failed"; sleep 10; continue; }
  entry=$(/system/bin/cmd package list packages --user 0 -U com.oneplus.camera 2>/dev/null | grep -E '^package:com\.oneplus\.camera uid:[0-9]+$')
  case "$entry" in 'package:com.oneplus.camera uid:'*) ;; *) broker_failed "Package UID unavailable"; sleep 5; continue;; esac
  uid=${entry##*:}
  case "$uid" in ''|*[!0-9]*) broker_failed "Invalid camera UID"; sleep 5; continue;; esac
  [ "$(/system/bin/cmd package list packages --user 0 --uid "$uid" -U 2>/dev/null)" = "$entry" ] || { broker_failed "UID ownership mismatch"; sleep 5; continue; }
  [ "$(/system/bin/cmd package path --user 0 com.oneplus.camera 2>/dev/null)" = "$p" ] || continue
  verify_service || { broker_failed "Service APK verification failed"; sleep 5; continue; }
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
    sed 's|^description=.*|description=[✓] Working|' "$D/module.prop" > "$tmp" && chmod 0644 "$tmp" && mv -f "$tmp" "$D/module.prop"
    printf '%s\n' 'Broker listening on verified socket' >> "$D/status.log"
  else
    broker_failed "Identity broker did not become ready"
  fi
  wait "$worker"
  code=$?
  worker=""
  log -t FajitaIdentitySupervisor "Worker exited $code"
  broker_failed "Identity worker exited $code"
  recover || log -t FajitaIdentitySupervisor 'Recovery pending'
  sleep 1
done
recover
