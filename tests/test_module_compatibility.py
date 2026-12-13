"""Exercise installer and boot logic without an Android device."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from scripts import profiles, stock_extract
SHELL = shutil.which("sh")
if os.name == "nt":
    git = shutil.which("git")
    if git:
        for parent in Path(git).resolve().parents:
            candidate = parent / "usr/bin/sh.exe"
            if candidate.is_file():
                SHELL = str(candidate)
                os.environ["PATH"] = str(candidate.parent) + os.pathsep + os.environ["PATH"]
                break


@unittest.skipUnless(SHELL, "POSIX shell required")
class ModuleCompatibilityTests(unittest.TestCase):
    TARGET = "android-15-kernel49"

    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.module = Path(cls.temp.name) / "module"
        cfg = profiles.load(cls.TARGET)
        profiles.stage_module(cls.module, cfg, profiles.resolve_native(stock_extract.SPEC["files"], cfg))

    def run_shell(self, script, *args):
        return subprocess.run([SHELL, "-c", script, "test", *args],
                              capture_output=True, text=True, timeout=30)

    def test_libui_rejects_non_elf(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "libui.so"
            path.write_bytes(bytes(1024))
            r = self.run_shell('sh "$1/check-libui.sh" "$2"', self.module.as_posix(), path.as_posix())
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("ELF", r.stderr)

    def test_dynamic_eis_patch(self):
        import hashlib
        import struct
        def encode(n):
            return struct.pack("<HH", 0xf240 | ((n >> 12) & 15) | (((n >> 11) & 1) << 10),
                               (((n >> 8) & 7) << 12) | (n & 255))
        reference = bytearray(i % 251 for i in range(156516))
        for off in (104104, 104318):
            reference[off:off+4] = encode(1784)
        sha = lambda b: hashlib.sha256(b).hexdigest()
        normalized = sha(reference[:104104] + reference[104108:104318] + reference[104322:])
        script = (self.module / "eis-abi.sh").read_text("ascii")
        script = script.replace("7d3fbd9dc64c6fb9e89c1b407e5eec7e6ec12c95264995932353a5fdc5d8f37d", sha(reference))
        script = script.replace("59c78621e51fb57b936217645204e41a899ee12dbd40f872e9a38cdb244e7f86", normalized)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            sh = root / "eis-abi.sh"
            sh.write_text(script, encoding="ascii", newline="\n")
            lib = root / "eis.so"
            def invoke(mode, size):
                return self.run_shell('sh "$1" "$2" "$3" "$4"', sh.as_posix(), mode, lib.as_posix(), str(size))
            for n in ((160,) if self.TARGET != profiles.DEFAULT else ()) + (1784, 1792, 2048, 4096):
                with self.subTest(size=n):
                    lib.write_bytes(reference)
                    r = invoke("stage", n)
                    self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                    wanted = bytearray(reference)
                    for off in (104104, 104318):
                        wanted[off:off+4] = encode(n)
                    self.assertEqual(lib.read_bytes(), wanted)
                    self.assertEqual(invoke("verify", n).returncode, 0)
                    self.assertNotEqual(invoke("verify", n+4).returncode, 0)
                    wanted[104318:104322] = encode(n-4 if n>1784 else n+4)
                    lib.write_bytes(wanted)
                    self.assertNotEqual(invoke("verify", n).returncode, 0)
            for n in (152, 156, 164, 1780, 1785, 4100) + ((160,) if self.TARGET == profiles.DEFAULT else ()):
                lib.write_bytes(reference)
                self.assertNotEqual(invoke("stage", n).returncode, 0)
                self.assertEqual(lib.read_bytes(), reference)
            changed = bytearray(reference)
            changed[100] ^= 1
            lib.write_bytes(changed)
            self.assertNotEqual(invoke("stage", 1784).returncode, 0)
            self.assertNotEqual(invoke("verify", 1784).returncode, 0)

    def test_replacement_payload_does_not_require_rom_preimages(self):
        import hashlib
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            stage = root / "module"
            rom = root / "rom"
            stage.mkdir()
            # A fixed parser result isolates the replacement/mount policy.
            (stage / "check-libui.sh").write_text("echo 1784\n", encoding="ascii")
            (stage / "eis-abi.sh").write_text("exit 0\n", encoding="ascii")
            script = (self.module / "check-native.sh").read_text("ascii")
            script = script.replace('"/$path"', '"' + rom.as_posix() + '/$path"')
            script = script.replace('/vendor/lib/libui.so', rom.as_posix() + '/vendor/lib/libui.so')
            check = stage / "check-native.sh"
            check.write_text(script, encoding="ascii", newline="\n")
            entries = []
            for row in (self.module / "blob-allowed-hashes.txt").read_text("ascii").splitlines():
                path, _, donor = row.split()
                data = ("bundled:" + path).encode()
                target = stage / "system" / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
                entries.append((path, data, hashlib.sha256(data).hexdigest(), donor))
            (stage / "blob-allowed-hashes.txt").write_text(
                "".join(f"{path} {h} {donor}\n" for path, data, h, donor in entries),
                encoding="ascii", newline="\n")
            def invoke(mode):
                return self.run_shell('sh "$1" "$2"', check.as_posix(), mode)
            # Even a completely missing ROM payload must not block installation.
            self.assertEqual(invoke("input").returncode, 0)
            for path, data, _, _ in entries:
                target = rom / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(b"foreign ROM binary")
            self.assertEqual(invoke("input").returncode, 0)
            self.assertNotEqual(invoke("output").returncode, 0)
            for path, data, _, _ in entries:
                (rom / path).write_bytes(data)
            self.assertEqual(invoke("output").returncode, 0)
            for path, data, _, _ in entries:
                target = stage / "system" / path
                target.write_bytes(data + b"corruption")
                self.assertNotEqual(invoke("input").returncode, 0)
                target.write_bytes(data)
                target = rom / path
                target.write_bytes(data + b"wrong mount")
                self.assertNotEqual(invoke("output").returncode, 0)
                target.write_bytes(data)

    def test_manager_detection(self):
        s = (self.module / "customize.sh").read_text("utf8")
        block = s[s.index('if [ "$KSU" = true ]; then'):s.index("# Check replacement payload integrity")]
        harness = ('abort() { echo "$*"; exit 1; }\n'
                   'ui_print() { echo "$*"; }\n'
                   'APATCH=$1; KSU=$2; MAGISK_VER_CODE=$3; MODPATH=$4; device=fajita\n')
        for flags, manager in [(('true','false',''), 'apatch'),
                               (('false','true',''), 'kernelsu'),
                               (('true','true','31000'), 'kernelsu'),
                               (('false','false','31000'), 'magisk')]:
            with self.subTest(manager=manager):
                result = self.run_shell(harness + block + '\nprintf "manager=%s\\n" "$manager"\n', *flags, self.module.as_posix())
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn('manager=' + manager, result.stdout.splitlines())
                self.assertEqual('! Metamodule required (APatch / KernelSU).' in result.stdout.splitlines(), manager != 'magisk')
                self.assertNotIn('- OPCamera ', result.stdout)
        self.assertNotEqual(self.run_shell(harness + block, 'false','false','', self.module.as_posix()).returncode, 0)

    def test_app_native_library_integrity(self):
        if self.TARGET == profiles.DEFAULT:
            self.assertFalse((self.module / "check-app-native.sh").exists())
            return
        import hashlib
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            camera = root / "system/app/OnePlusCamera"
            lib = camera / "lib/arm64"
            lib.mkdir(parents=True)
            script = root / "check-app-native.sh"
            script.write_bytes((self.module / script.name).read_bytes())
            rows = []
            for i in range(22):
                name = f"libtest{i}.so"
                data = name.encode("ascii")
                (lib / name).write_bytes(data)
                rows.append(f"{hashlib.sha256(data).hexdigest()}  lib/arm64/{name}\n")
            manifest = root / "app-native-hashes.txt"
            manifest.write_text("".join(rows), "ascii", newline="\n")
            def invoke():
                return self.run_shell('sh "$1" input', script.as_posix())
            self.assertEqual(invoke().returncode, 0)
            (lib / "libtest0.so").write_bytes(b"corrupted")
            self.assertNotEqual(invoke().returncode, 0)
            (lib / "libtest0.so").write_bytes(b"libtest0.so")
            manifest.write_text("".join(rows[:-1]), "ascii", newline="\n")
            self.assertNotEqual(invoke().returncode, 0)

    def test_device_detection(self):
        harness = ('getprop() { case "$1" in -Z) echo "$CONTEXT" ;; ro.board.platform) echo "$PLATFORM" ;; '
                   'ro.build.version.sdk) echo "$SDK" ;; ro.product.device) echo "$DEV" ;; '
                   'ro.product.model) echo "$MODEL" ;; esac; }\n'
                   'uname() { echo "$KERNEL"; }\n')
        script = 'PLATFORM=$1; SDK=$2; DEV=$3; MODEL=$4; KERNEL=$5; CONTEXT=$6;\n' + harness + '. "$7/check-device.sh" || exit 1; echo "$device"'
        context = 'u:object_r:camera_prop:s0'
        for platform,sdk,dev,model,kernel,ctx,want in [
            ('sdm845','35','OnePlus6','ONEPLUS A6003','4.9.337-perf',context,'enchilada'),
            ('sdm845','37','OnePlus6','ONEPLUS A6003','4.9.337-perf',context,None),
            ('sdm845','35','fajita','','4.19.325',context,None),
            ('sdm845','35','OnePlus6T','ONEPLUS A6013','4.9.337-perf',context,'fajita'),
            ('sdm845','35','fajita','','4.9.337',context,'fajita'),
            ('sdm845','37','fajita','','4.19.325',context,None),
            ('sdm845','35','fajita','','4.9.337','u:object_r:default_prop:s0',None),
            ('sdm845','35','fajita','','4.9.337','',None),
            ('kona','35','fajita','','4.9.337',context,None),
            ('sdm845','36','fajita','','4.9.337',context,None),
            ('sdm845','37','unknown','','4.9.337',context,None),
        ]:
            result = self.run_shell(script, platform,sdk,dev,model,kernel,ctx,self.module.as_posix())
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
                result = subprocess.run([SHELL, (self.module/'migrate-module-id.sh').as_posix(), root.as_posix()],
                                        capture_output=True,text=True,timeout=10)
                self.assertEqual(result.returncode,0,result.stderr)
                self.assertTrue(all((p/'disable').exists() for p in paths))
                self.assertFalse((keep/'disable').exists())

    def test_unknown_aac_profile_is_not_overlaid(self):
        with tempfile.TemporaryDirectory() as temp:
            src = Path(temp)/'source'; dest = Path(temp)/'dest'
            (src/'etc').mkdir(parents=True)
            (src/'etc/media_profiles_vendor.xml').write_text('<unknown/>','utf8')
            result = subprocess.run([SHELL, (self.module/'stage-aac-profiles.sh').as_posix(),src.as_posix(),dest.as_posix()],
                                    capture_output=True,text=True,timeout=10)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertFalse(dest.exists())

    def test_rom_camera_replacement(self):
        # Keep logical Android paths intact; redirect only file accesses into a fixture.
        check = (self.module / "check-camera-package.sh").read_text("utf8")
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


class Android17ModuleCompatibilityTests(ModuleCompatibilityTests):
    TARGET = profiles.DEFAULT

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
            result = self.run_shell(script, platform,sdk,dev,model,self.module.as_posix())
            self.assertEqual(result.returncode == 0, want is not None, result.stderr)
            if want:
                self.assertEqual(result.stdout.strip(), want)
