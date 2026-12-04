#!/system/bin/sh
D=${0%/*}
case "$1" in
    input) base="$D/system/app/OnePlusCamera" ;;
    output) base="/system/app/OnePlusCamera" ;;
    *) exit 1 ;;
esac
[ -s "$D/app-native-hashes.txt" ] || exit 1
count=0
while read -r expected path; do
    case "$path" in lib/arm64/lib*.so) ;; *) exit 1 ;; esac
    case "$path" in *[!a-zA-Z0-9_./-]*|*..*|lib/arm64/*/*) exit 1 ;; esac
    [ "${#expected}" = 64 ] && [ -f "$base/$path" ] && [ ! -L "$base/$path" ] || exit 1
    sum=$(sha256sum "$base/$path") || exit 1
    [ "${sum%% *}" = "$expected" ] || { echo "App native library mismatch: $path"; exit 1; }
    count=$((count+1))
done < "$D/app-native-hashes.txt"
[ "$count" = 22 ] || exit 1
echo "Camera ARM64 libraries: $count verified"
