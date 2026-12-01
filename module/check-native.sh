#!/system/bin/sh
# Usage: check-native.sh input|output; input permits an exact previous port build.
D=${0%/*}
mode=$1
[ "$mode" = input ] || [ "$mode" = output ] || exit 1
[ -s "$D/native-hashes.txt" ] || exit 1
while read -r path original patched source; do
  [ -n "$path" ] || continue
  case "$path" in vendor/lib/*) ;; *) exit 1;; esac
  staged="$D/system/$path"
  [ -f "$staged" ] || { echo "Missing staged $path"; exit 1; }
  staged_sum=$(sha256sum "$staged") || exit 1
  [ "${staged_sum%% *}" = "$patched" ] || { echo "Staged checksum mismatch: $path"; exit 1; }
  if [ "$mode" = input ] && [ "$source" = stock ] && [ ! -e "/$path" ]; then continue; fi
  sum=$(sha256sum "/$path" 2>/dev/null) || { echo "Missing $path"; exit 1; }
  sum=${sum%% *}
  if [ "$mode" = input ]; then
    [ "$sum" = "$original" ] || [ "$sum" = "$patched" ] || { echo "Incompatible $path"; exit 1; }
  else
    [ "$sum" = "$patched" ] || { echo "Inactive patch: $path"; exit 1; }
  fi
done < "$D/native-hashes.txt"
sum=$(sha256sum /system/lib/libui.so 2>/dev/null) || exit 1
[ "${sum%% *}" = f04be76f15cb71694fd9d25fb67f566adf18005be7106be913618e252a6fdd7c ] || { echo 'Unsupported 32-bit libui ABI'; exit 1; }
