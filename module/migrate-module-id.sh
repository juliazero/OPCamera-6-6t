#!/system/bin/sh
# Flag the installed and any queued copy before the root manager mounts modules on reboot.
root=${1:?missing module base directory}
old_id=fajita_hal_ab
created=
for location in modules modules_update; do
    dir="$root/$location/$old_id"
    if [ ! -d "$dir" ] || [ -f "$dir/disable" ] || [ -f "$dir/remove" ]; then
        continue
    fi
    if (set -C; : > "$dir/disable"); then
        created="$created $location"
    elif [ ! -f "$dir/disable" ]; then
        # Remove only markers created by this failed migration.
        for changed in $created; do
            rm -f "$root/$changed/$old_id/disable"
        done
        exit 1
    fi
done
if [ -n "$created" ]; then
    printf '%s\n' "- Previous OPCamera ($old_id) disabled. It will stay unmounted after reboot."
fi
