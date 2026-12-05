#!/system/bin/sh
# Adapt the two MOVW r0 allocation instructions in the verified EIS template.
# Usage: eis-abi.sh verify FILE [SIZE] | stage FILE SIZE
set -eu
mode=$1
file=$2
size=${3:-}
reference=7d3fbd9dc64c6fb9e89c1b407e5eec7e6ec12c95264995932353a5fdc5d8f37d
normalized=59c78621e51fb57b936217645204e41a899ee12dbd40f872e9a38cdb244e7f86
valid_size() {
    case "$1" in ''|*[!0-9]*) return 1 ;; esac
    [ "$1" -eq 160 ] || { [ "$1" -ge 1784 ] && [ "$1" -le 4096 ] && [ "$(($1 % 4))" -eq 0 ]; }
}
hash() {
    h=$(sha256sum "$1") || return 1
    printf '%s\n' "${h%% *}"
}
check_base() {
    [ -f "$1" ] && [ "$(stat -c %s "$1")" = 156516 ] || return 1
    # Retain every byte except the two four-byte MOVW r0 instructions.
    h=$( { head -c 104104 "$1"; tail -c +104109 "$1" | head -c 210; tail -c +104323 "$1"; } | sha256sum) || return 1
    [ "${h%% *}" = "$normalized" ]
}
encode() {
    # Thumb-2 MOVW r0, #imm16; return four little-endian decimal bytes.
    n=$1
    hi=$((0xf240 | ((n >> 12) & 15) | (((n >> 11) & 1) << 10)))
    lo=$((((n >> 8) & 7) << 12 | (n & 255)))
    printf '%d %d %d %d\n' "$((hi & 255))" "$((hi >> 8))" "$((lo & 255))" "$((lo >> 8))"
}
read_insn() {
    set -- $(od -An -v -tu1 -j "$2" -N 4 "$1")
    [ "$#" = 4 ] || return 1
    printf '%d %d %d %d\n' "$1" "$2" "$3" "$4"
}
verify() {
    check_base "$1" || return 1
    ins=$(read_insn "$1" 104104) || return 1
    set -- $ins
    hi=$(($1 | ($2 << 8))); lo=$(($3 | ($4 << 8)))
    detected=$((((hi & 15) << 12) | (((hi >> 10) & 1) << 11) | (((lo >> 12) & 7) << 8) | (lo & 255)))
    valid_size "$detected" || return 1
    [ "$ins" = "$(encode "$detected")" ] || return 1
    # Both sites must encode exactly the same allocation size.
    [ "$(read_insn "$file" 104318)" = "$ins" ] || return 1
    [ -z "$size" ] || [ "$detected" = "$size" ] || return 1
}
case "$mode" in
    verify)
        verify "$file" || { echo "Invalid EIS ABI patch: $file" >&2; exit 1; }
        ;;
    stage)
        valid_size "$size" || exit 1
        [ "$(hash "$file")" = "$reference" ] || { echo "Unexpected EIS template hash" >&2; exit 1; }
        tmp="$file.abi.$$"
        trap 'rm -f "$tmp" "$tmp.insn"' EXIT HUP INT TERM
        cp "$file" "$tmp"
        set -- $(encode "$size")
        # A regular four-byte temporary file avoids binary data in shell variables.
        printf '%b' "$(printf '\\0%03o\\0%03o\\0%03o\\0%03o' "$1" "$2" "$3" "$4")" > "$tmp.insn"
        [ "$(stat -c %s "$tmp.insn")" = 4 ] || exit 1
        for offset in 104104 104318; do
            dd if="$tmp.insn" of="$tmp" bs=1 seek="$offset" conv=notrunc 2>/dev/null || exit 1
        done
        sh "$0" verify "$tmp" "$size" || exit 1
        mv -f "$tmp" "$file"
        echo "EIS: GraphicBuffer allocation $size bytes"
        ;;
    *) exit 1 ;;
esac
