#!/system/bin/sh
# Input checks the replacement payload, not the files that will be hidden.
# Output checks the effective mounts against the verified payload.
D=${0%/*}
mode=$1
[ "$mode" = input ] || [ "$mode" = output ] || exit 1
[ -s "$D/blob-allowed-hashes.txt" ] || exit 1
size=$(sh "$D/check-libui.sh" /system/lib/libui.so) || exit 1
case "$size" in ''|*[!0-9]*) exit 1 ;; esac
if [ -e /vendor/lib/libui.so ] || [ -L /vendor/lib/libui.so ]; then
    vendor_size=$(sh "$D/check-libui.sh" /vendor/lib/libui.so) || exit 1
    [ "$size" = "$vendor_size" ] || { echo "Different system/vendor GraphicBuffer sizes"; exit 1; }
fi
echo "GraphicBuffer ABI: $size bytes, native buffer offset 8"
eis=vendor/lib/camera/components/com.oneplus.node.eis.so
count=0
found_eis=0
while read -r path expected donor; do
    [ -n "$path" ] || continue
    case "$path" in vendor/lib/*) ;; *) exit 1;; esac
    staged="$D/system/$path"
    [ -f "$staged" ] || { echo "Missing staged $path"; exit 1; }
    count=$((count+1))
    if [ "$path" = "$eis" ]; then
        found_eis=$((found_eis+1))
        if [ "$mode" = output ]; then
            sh "$D/eis-abi.sh" verify "$staged" "$size" || exit 1
            cmp -s "$staged" "/$path" || { echo "Inactive EIS patch: $path"; exit 1; }
            continue
        fi
    fi
    staged_sum=$(sha256sum "$staged") || exit 1
    [ "${staged_sum%% *}" = "$expected" ] || { echo "Staged checksum mismatch: $path"; exit 1; }
    if [ "$mode" = output ]; then
        sum=$(sha256sum "/$path" 2>/dev/null) || { echo "Missing mounted $path"; exit 1; }
        [ "${sum%% *}" = "$expected" ] || { echo "Inactive patch: $path"; exit 1; }
    fi
done < "$D/blob-allowed-hashes.txt"
[ "$count" = 6 ] && [ "$found_eis" = 1 ] || { echo "Incomplete native payload manifest"; exit 1; }
if [ "$mode" = input ]; then
    sh "$D/eis-abi.sh" stage "$D/system/$eis" "$size" || exit 1
fi
