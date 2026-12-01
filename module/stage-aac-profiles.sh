#!/system/bin/sh
# Stage only the exact tested SDM845 profile; preserve other ROM variants.
set -eu
SRC=$1
DEST=$2
name=media_profiles_vendor.xml
file="$SRC/etc/$name"
[ -f "$file" ] || exit 0
hash=$(sha256sum "$file" | cut -d ' ' -f1)
case "$hash" in
    2d9234807f19b598d6752ed4da65c419737ba35b469f53fe0b490e035bba141c) mode=patch ;;
    b256a24dfecd706b6d281c6ea1443478a0b0c4ef545c08566faa3f6a6d11fa15) mode=copy ;;
    *) echo "AAC: leaving unverified ROM profile $name unchanged"; exit 0 ;;
esac
mkdir -p "$DEST/etc"
if [ "$mode" = patch ]; then
    sed '/<AudioEncoderCap name="aac" enabled="true"/,/\/>/s/maxBitRate="96000"/maxBitRate="192000"/' "$file" > "$DEST/etc/$name.tmp"
else
    cp "$file" "$DEST/etc/$name.tmp"
fi
if [ "$(sha256sum "$DEST/etc/$name.tmp" | cut -d ' ' -f1)" != b256a24dfecd706b6d281c6ea1443478a0b0c4ef545c08566faa3f6a6d11fa15 ]; then
    rm -f "$DEST/etc/$name.tmp"
    echo "AAC: unexpected patched profile $name" >&2
    exit 1
fi
mv "$DEST/etc/$name.tmp" "$DEST/etc/$name"
echo "AAC: staged 192 kb/s cap for $name"
