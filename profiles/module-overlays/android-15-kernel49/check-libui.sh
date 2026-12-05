#!/system/bin/sh
# Output only the detected allocation size. Diagnostics go to stderr.
case "$0" in */*) D=${0%/*} ;; *) D=. ;; esac
file=${1:-/system/lib/libui.so}
[ -f "$file" ] || { echo "Missing 32-bit libui: $file" >&2; exit 1; }
size=$(stat -c %s "$file") || exit 1
[ "$size" -ge 52 ] && [ "$size" -le 2097152 ] || { echo "Invalid libui size: $file" >&2; exit 1; }
# Read only; the APK and ROM libraries are never modified.
od -An -v -tu1 "$file" | awk -v layout="$D/libui-layout.txt" -v layout15="$D/compat/android-35/libui-layout.txt" -f "$D/libui-abi.awk"
