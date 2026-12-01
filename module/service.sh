#!/system/bin/sh
MODDIR=${0%/*}
[ -f "$MODDIR/disable" ] && exit 0
[ -f "$MODDIR/remove" ] && exit 0
[ -f "$MODDIR/skip_mount" ] && exit 0
case "$(cat "$MODDIR/root-manager" 2>/dev/null)" in
    apatch) exec su -M -c "sh '$MODDIR/boot-status.sh'" ;;
    magisk) exec su -mm -c "sh '$MODDIR/boot-status.sh'" ;;
    *) exec sh "$MODDIR/boot-status.sh" ;;
esac
