#!/system/bin/sh
[ "$(getprop ro.board.platform)" = sdm845 ] || return 1
# Only ROMs with a compatible stock RTB property context are eligible.
case "$(uname -r)" in 4.9.*) ;; *) return 1 ;; esac
[ "$(getprop -Z persist.camera.dualcam.mode)" = u:object_r:camera_prop:s0 ] || return 1
case "$(getprop ro.build.version.sdk)" in 35|37) ;; *) return 1 ;; esac
DEVICES="$(getprop ro.product.device) $(getprop ro.product.vendor.device) $(getprop ro.product.system.device) $(getprop ro.product.odm.device) $(getprop ro.build.product)"
MODEL="$(getprop ro.product.model)"
case "$MODEL" in
  A6000|A6003|"ONEPLUS A6000"|"ONEPLUS A6003") device=enchilada ;;
  A6010|A6013|"ONEPLUS A6010"|"ONEPLUS A6013") device=fajita ;;
  *) case " $DEVICES " in
    *" enchilada "*|*" OnePlus6 "*) device=enchilada ;;
    *" fajita "*|*" OnePlus6T "*) device=fajita ;;
    *) return 1 ;;
  esac ;;
esac
