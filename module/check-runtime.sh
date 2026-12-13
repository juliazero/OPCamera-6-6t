#!/system/bin/sh
D=${0%/*}
fail() { printf '%s\n' "FAIL: $*"; exit 1; }
i=0
while :; do
    hals="$(timeout 15 lshal list --types=b --neat -i -p -S 2>/dev/null)"
    provider="$(printf '%s\n' "$hals" | awk '$1 ~ /^android[.]hardware[.]camera[.]provider@[0-9.]+::ICameraProvider\// && $2 ~ /^[0-9]+$/ && $3=="alive" {print $2; exit}')"
    [ -n "$provider" ] && break
    [ "$i" -lt 5 ] || fail "Camera provider HIDL service not responsive"
    i=$((i+1))
    sleep 2
done
uid_state="$(timeout 10 cmd media.camera get-uid-state com.oneplus.camera --user 0 2>/dev/null)"
case "$uid_state" in active|idle) ;; *) fail "CameraService did not answer UID state query" ;; esac
printf '%s\n' "PASS: CameraService responsive; HIDL provider PID=$provider alive"
# Use Android's process list rather than a root-manager-specific pidof.
# Accept only one exact process name and retry transient discovery failures.
find_process() {
    /system/bin/ps -A -o PID,NAME | awk -v name="$1" '$2==name && $1 ~ /^[0-9]+$/ {pid=$1; count++} END {if (count==1) print pid; else exit 1}'
}
i=0
while :; do
    zygote="$(find_process zygote64)"
    system_server="$(find_process system_server)"
    [ -n "$zygote" ] && [ -n "$system_server" ] && break
    [ "$i" -lt 10 ] || fail "Cannot identify Zygote or system_server"
    i=$((i+1))
    sleep 2
done
check_view() {
    cmp -s "$2" "/proc/$1/root$2" || fail "Process $1 missing, unreadable or mismatched: $2"
    global_context="$(ls -Zd "$2" 2>/dev/null | awk '{print $1}')"
    process_context="$(ls -Zd "/proc/$1/root$2" 2>/dev/null | awk '{print $1}')"
    case "$global_context" in
        u:object_r:*:s0) ;;
        *) fail "Cannot read file context: $2" ;;
    esac
    [ "$global_context" = "$process_context" ] || fail "Process $1 context mismatch: $2"
    case "$2" in
        /vendor/lib/*) expected_context=u:object_r:vendor_file:s0 ;;
        /vendor/etc/*) expected_context=u:object_r:vendor_configs_file:s0 ;;
        /system/app/*) expected_context=u:object_r:system_file:s0 ;;
        *) fail "Unexpected runtime validation path: $2" ;;
    esac
    [ "$process_context" = "$expected_context" ] || fail "Unexpected context $process_context: $2"
}
# The vendor HAL is 32-bit; use its own process view instead of SPHAL
# assumptions from the 8T port. The dynamic EIS ABI patch was verified by
# check-native.sh before this check.
while read -r path expected accepted; do
    [ -n "$path" ] || continue
    check_view "$provider" "/$path"
done < "$D/blob-allowed-hashes.txt"
if [ -f "$D/system/vendor/etc/media_profiles_vendor.xml" ]; then
    check_view "$provider" /vendor/etc/media_profiles_vendor.xml
fi
check_app_view() {
    pid="$1"
    for name in OnePlusCamera OnePlusCameraService; do
        check_view "$pid" "/system/app/$name/$name.apk"
    done
    if [ -f "$D/app-native-hashes.txt" ]; then
        while read -r expected path; do
            [ -n "$path" ] || continue
            check_view "$pid" "/system/app/OnePlusCamera/$path"
        done < "$D/app-native-hashes.txt"
    fi
}
check_app_view "$zygote"
check_app_view "$system_server"
for pkg in com.oneplus.camera com.oneplus.camera.service; do
    for pid in $(/system/bin/pidof "$pkg"); do
        case "$pid" in *[!0-9]*) continue ;; esac
        [ -d "/proc/$pid" ] || continue
        check_app_view "$pid"
        printf '%s\n' "PASS: running $pkg process $pid mount view"
    done
done
[ "$(find_process zygote64)" = "$zygote" ] || fail "Zygote restarted during checks"
[ -d "/proc/$provider" ] || fail "Camera HAL restarted during checks"
printf '%s\n' "PASS: boot readiness (process views, live Binder/HIDL services); capture not exercised"
