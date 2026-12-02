#!/system/bin/sh
# Sourced by the installer. REPLACE is consumed by the root manager.
# Never modify Package Manager state or the original ROM.
PREVIOUS=/data/adb/modules/opcamera_6_6t
PLAN="$MODPATH/rom-camera-replacements.txt"
: > "$PLAN" || return 1

normalize_apk() {
    case "$1" in
        /system_ext/*|/product/*|/vendor/*) printf '/system%s\n' "$1" ;;
        /system/*) printf '%s\n' "$1" ;;
        *) return 1 ;;
    esac
}

valid_dir() {
    case "$1" in *[!a-zA-Z0-9_./-]*|*/../*|*/./*|*//*|*/..|*/.) return 1 ;; esac
    case "$1" in
        /system/app/*|/system/priv-app/*) tail=${1#/system/} ;;
        /system/system_ext/app/*|/system/system_ext/priv-app/*|/system/product/app/*|/system/product/priv-app/*|/system/vendor/app/*|/system/vendor/priv-app/*) tail=${1#/system/}; tail=${tail#*/} ;;
        *) return 1 ;;
    esac
    tail=${tail#*/}
    case "$tail" in ''|*/*) return 1 ;; esac
}

add_replacement() {
    valid_dir "$1" || return 1
    grep -Fxq "$1" "$PLAN" && return 0
    printf '%s\n' "$1" >> "$PLAN" || return 1
    REPLACE="$REPLACE $1"
    ui_print "- Replace ROM camera directory: $1"
}

check_package() {
    pkg="$1"
    dest="$2"
    # Include disabled/uninstalled-for-user packages, not just launchable apps.
    entries=$(pm list packages -u -f --user 0 "$pkg" 2>/dev/null) || return 1
    active=$(printf '%s\n' "$entries" | awk -v pkg="$pkg" 'substr($0,1,8)=="package:" && substr($0,length($0)-length(pkg))=="=" pkg {print substr($0,9,length($0)-9-length(pkg))}')
    if [ -z "$active" ]; then
        for apk in "${dest%/*}"/*.apk; do
            [ ! -f "$apk" ] || return 1
        done
        return 0
    fi
    case "$active" in
        /data/*) ui_print "! Uninstall $pkg (user app or system-app update), then reinstall this module."; return 1 ;;
        *[!a-zA-Z0-9_./-]*) return 1 ;;
    esac
    canonical=$(normalize_apk "$active") || { ui_print "! Unsupported APK location: $active"; return 1; }
    case "$canonical" in *.apk) ;; *) return 1 ;; esac
    dir=${canonical%/*}
    valid_dir "$dir" || return 1
    [ -f "$active" ] && [ ! -L "${active%/*}" ] || return 1
    if [ "$dir" != "${dest%/*}" ]; then
        for apk in "${dest%/*}"/*.apk; do
            [ ! -f "$apk" ] || { ui_print "! Destination already occupied: $apk"; return 1; }
        done
    fi
    # Only the previous verified module may carry forward its hidden directories.
    if [ "$canonical" = "$dest" ] && [ -f "$PREVIOUS$dest" ] && cmp -s "$PREVIOUS$dest" "$active"; then
        for apk in "${active%/*}"/*.apk; do
            [ ! -f "$apk" ] || [ "$apk" = "$active" ] || return 1
        done
        own_count=$((own_count+1))
        return 0
    fi
    # Do not replace a directory containing an unrelated APK.
    paths=$(pm path --user 0 "$pkg" 2>/dev/null)
    for apk in "${active%/*}"/*.apk; do
        [ -f "$apk" ] || continue
        [ "$apk" = "$active" ] || printf '%s\n' "$paths" | grep -Fxq "package:$apk" || { ui_print "! Shared APK directory: ${active%/*}"; return 1; }
    done
    # Also replace canonical destinations, to mask stale splits and oat files.
    add_replacement "$dir"
}

own_count=0
check_package com.oneplus.camera /system/app/OnePlusCamera/OnePlusCamera.apk || return 1
check_package com.oneplus.camera.service /system/app/OnePlusCameraService/OnePlusCameraService.apk || return 1

# Preserve masks on upgrades, when the original ROM directories are already hidden.
# Trust the plan only with both verified previous APKs; revalidate each path.
# Magisk uses .replace, APatch/KernelSU use opaque overlay directories.
if [ "$own_count" -eq 2 ] && [ -f "$PREVIOUS/rom-camera-replacements.txt" ]; then
    while IFS= read -r dir; do
        valid_dir "$dir" || return 1
        [ -d "$PREVIOUS$dir" ] || return 1
        case "$(cat "$PREVIOUS/root-manager" 2>/dev/null)" in
            magisk) [ -f "$PREVIOUS$dir/.replace" ] || return 1 ;;
            apatch|kernelsu) : ;; # REPLACE will recreate the manager-specific opaque marker.
            *) return 1 ;;
        esac
        add_replacement "$dir" || return 1
    done < "$PREVIOUS/rom-camera-replacements.txt"
fi
return 0
