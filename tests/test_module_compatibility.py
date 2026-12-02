"""Exercise installer and boot logic without an Android device."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

MODULE = Path(__file__).resolve().parents[1] / "module"
SHELL = shutil.which("sh")
if not SHELL and os.name == "nt":
    git = shutil.which("git")
    if git:
        for parent in Path(git).resolve().parents:
            candidate = parent / "usr/bin/sh.exe"
            if candidate.is_file():
                SHELL = str(candidate)
                break


@unittest.skipUnless(SHELL, "POSIX shell required")
class ModuleCompatibilityTests(unittest.TestCase):
    def run_shell(self, script, *args):
        return subprocess.run([SHELL, "-c", script, "test", *args],
                              capture_output=True, text=True, timeout=15)

    def test_manager_detection(self):
        s = (MODULE / "customize.sh").read_text("utf8")
        block = s[s.index('if [ "$KSU" = true ]; then'):s.index("# Check the payload")]
        harness = ('abort() { echo "$*"; exit 1; }\n'
                   'ui_print() { echo "$*"; }\n'
                   'APATCH=$1; KSU=$2; MAGISK_VER_CODE=$3; MODPATH=$4; device=fajita\n')
        for flags, manager in [(('true','false',''), 'apatch'),
                               (('false','true',''), 'kernelsu'),
                               (('true','true','31000'), 'kernelsu'),
                               (('false','false','31000'), 'magisk')]:
            with self.subTest(manager=manager):
                result = self.run_shell(harness + block, *flags, MODULE.as_posix())
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn('/ ' + manager, result.stdout)
                self.assertEqual('mounting metamodule is required' in result.stdout, manager != 'magisk')
        self.assertNotEqual(self.run_shell(harness + block, 'false','false','', MODULE.as_posix()).returncode, 0)

    def test_device_detection(self):
        harness = ('getprop() { case "$1" in ro.board.platform) echo "$1_PLATFORM" ;; '
                   'ro.build.version.sdk) echo "$SDK" ;; ro.product.device) echo "$DEV" ;; '
                   'ro.product.model) echo "$MODEL" ;; esac; }\n')
        harness = harness.replace('"$1_PLATFORM"', '"$PLATFORM"')
        script = 'PLATFORM=$1; SDK=$2; DEV=$3; MODEL=$4;\n' + harness + '. "$5/check-device.sh" || exit 1; echo "$device"'
        for platform,sdk,dev,model,want in [('sdm845','37','OnePlus6','ONEPLUS A6003','enchilada'),
                                            ('sdm845','37','OnePlus6T','ONEPLUS A6013','fajita'),
                                            ('sdm845','37','fajita','','fajita'),
                                            ('kona','37','fajita','',None),
                                            ('sdm845','36','fajita','',None),
                                            ('sdm845','37','unknown','',None)]:
            result = self.run_shell(script, platform,sdk,dev,model,MODULE.as_posix())
            self.assertEqual(result.returncode == 0, want is not None, result.stderr)
            if want:
                self.assertEqual(result.stdout.strip(), want)

    def test_migration(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            paths = [root / loc / 'fajita_hal_ab' for loc in ('modules','modules_update')]
            for path in paths:
                path.mkdir(parents=True)
            keep = root/'modules'/'opcamera_6_6t'; keep.mkdir()
            for _ in range(2):
                result = subprocess.run([SHELL, (MODULE/'migrate-module-id.sh').as_posix(), root.as_posix()],
                                        capture_output=True,text=True,timeout=10)
                self.assertEqual(result.returncode,0,result.stderr)
                self.assertTrue(all((p/'disable').exists() for p in paths))
                self.assertFalse((keep/'disable').exists())

    def test_unknown_aac_profile_is_not_overlaid(self):
        with tempfile.TemporaryDirectory() as temp:
            src = Path(temp)/'source'; dest = Path(temp)/'dest'
            (src/'etc').mkdir(parents=True)
            (src/'etc/media_profiles_vendor.xml').write_text('<unknown/>','utf8')
            result = subprocess.run([SHELL, (MODULE/'stage-aac-profiles.sh').as_posix(),src.as_posix(),dest.as_posix()],
                                    capture_output=True,text=True,timeout=10)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertFalse(dest.exists())

    def test_rom_camera_replacement(self):
        # Keep logical Android paths intact; redirect only file accesses into a fixture.
        check = (MODULE / "check-camera-package.sh").read_text("utf8")
        check = check.replace('PREVIOUS=/data/adb/modules/opcamera_6_6t', 'PREVIOUS="$FIXTURE/previous"')
        check = check.replace('"${dest%/*}"/*.apk', '"$FIXTURE${dest%/*}"/*.apk')
        check = check.replace('"${active%/*}"/*.apk', '"$FIXTURE${active%/*}"/*.apk')
        check = check.replace('[ -f "$active" ]', '[ -f "$FIXTURE$active" ]')
        check = check.replace('[ ! -L "${active%/*}" ]', '[ ! -L "$FIXTURE${active%/*}" ]')
        check = check.replace('cmp -s "$PREVIOUS$dest" "$active"', 'cmp -s "$PREVIOUS$dest" "$FIXTURE$active"')
        check = check.replace('[ "$apk" = "$active" ]', '[ "${apk#$FIXTURE}" = "$active" ]')
        check = check.replace('"package:$apk"', '"package:${apk#$FIXTURE}"')
        harness = r"""
FIXTURE=$1; MODPATH=$FIXTURE/staging; CAM=$2; SVC=$3
ui_print() { printf '%s\n' "$*"; }
pm() {
    case "$*" in *com.oneplus.camera.service) p=$SVC; pkg=com.oneplus.camera.service ;; *) p=$CAM; pkg=com.oneplus.camera ;; esac
    [ -n "$p" ] || return 0
    case "$1" in list) printf 'package:%s=%s\n' "$p" "$pkg" ;; path) printf 'package:%s\n' "$p" ;; esac
}
. "$FIXTURE/check.sh" || exit 1
printf 'REPLACE=%s\n' "$REPLACE"
"""
        canonical = "/system/app/OnePlusCamera/OnePlusCamera.apk"
        service = "/system/app/OnePlusCameraService/OnePlusCameraService.apk"
        evo = "/system_ext/priv-app/OnePlusCamera/OnePlusCamera.apk"
        evo_service = "/system/priv-app/OnePlusCameraService/OnePlusCameraService.apk"
        for cam, svc, expected, extra in [
            ("", "", [], None),
            (evo, evo_service, ["/system/system_ext/priv-app/OnePlusCamera", "/system/priv-app/OnePlusCameraService"], None),
            ("/product/app/CustomCam/Camera.apk", "/vendor/app/CustomSvc/Service.apk", ["/system/product/app/CustomCam", "/system/vendor/app/CustomSvc"], None),
            (canonical, service, ["/system/app/OnePlusCamera", "/system/app/OnePlusCameraService"], None),
            ("/data/app/old/base.apk", "", None, None),
            ("/odm/app/Camera/Camera.apk", "", None, None),
            ("/system/app/Camera.apk", "", None, None),
            (evo, "", None, "/system_ext/priv-app/OnePlusCamera/Other.apk"),
        ]:
            with self.subTest(cam=cam, svc=svc, extra=extra), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                (root/"staging").mkdir()
                (root/"check.sh").write_text(check,"utf8")
                for path in (cam,svc,extra):
                    if path:
                        f=root/path.lstrip("/");f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(b"apk")
                result=self.run_shell(harness,root.as_posix(),cam,svc)
                self.assertEqual(result.returncode == 0, expected is not None, result.stdout+result.stderr)
                if expected is not None:
                    self.assertEqual((root/"staging/rom-camera-replacements.txt").read_text().splitlines(),expected)
        # Upgrading our mounted packages retains previously staged .replace markers.
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);(root/"staging").mkdir();(root/"check.sh").write_text(check,"utf8")
            for path in (canonical, service):
                for prefix in ("", "previous"):
                    f=root/prefix/path.lstrip("/");f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(b"own")
            mask="/system/system_ext/priv-app/OnePlusCamera"
            marker=root/"previous"/mask.lstrip("/")/".replace"
            marker.parent.mkdir(parents=True);marker.touch()
            (root/"previous/rom-camera-replacements.txt").write_text(mask+"\n",newline="\n")
            for manager in ("magisk","apatch","kernelsu"):
                (root/"previous/root-manager").write_text(manager+"\n",newline="\n")
                if manager != "magisk":
                    marker.unlink(missing_ok=True)
                result=self.run_shell(harness,root.as_posix(),canonical,service)
                self.assertEqual(result.returncode,0,result.stdout+result.stderr)
                self.assertEqual((root/"staging/rom-camera-replacements.txt").read_text().splitlines(),[mask])
