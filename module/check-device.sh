#!/system/bin/sh
case "$(getprop ro.product.device)" in
  OnePlus6|OnePlus6T|enchilada|fajita) ;;
  *) return 1;;
esac
[ "$(getprop ro.board.platform)" = sdm845 ] || return 1
[ "$(getprop ro.build.version.sdk)" = 37 ] || return 1
