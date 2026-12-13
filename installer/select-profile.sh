#!/system/bin/sh
# Root manager has extracted the universal ZIP into MODPATH.
[ "$BOOTMODE" = true ] || abort "! Install from the root manager app, not recovery."
selected=
for candidate in "$MODPATH"/variants/*; do
    [ -d "$candidate/files" ] || continue
    [ -f "$candidate/files/check-device.sh" ] || abort "! Missing compatibility gate."
    if ( . "$candidate/files/check-device.sh" ); then
        [ -z "$selected" ] || abort "! Ambiguous compatibility profile."
        selected="$candidate"
    fi
done
[ -n "$selected" ] || abort "! Unsupported Android, kernel, device or ROM policy."
ui_print " "
ui_print "- Compatibility profile: ${selected##*/}"
# Only the selected payload may enter the mounted system tree.
cp -R "$selected/files/." "$MODPATH/" || abort "! Could not stage compatibility profile."
cp "$selected/selected.sha256" "$MODPATH/SHA256SUMS.txt" || abort "! Missing profile checksums."
( cd "$MODPATH" && sha256sum -c SHA256SUMS.txt >/dev/null ) || abort "! Profile payload verification failed."
rm -rf "$MODPATH/variants" || abort "! Could not discard unused compatibility files."
printf '%s\n' "${selected##*/}" > "$MODPATH/compatibility-profile" || abort "! Could not record compatibility profile."
# Source, not execute: REPLACE and manager helpers must remain in this shell.
. "$MODPATH/install-profile.sh"
