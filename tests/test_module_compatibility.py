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
