"""Test the actual installer dispatcher without modifying an Android device."""
from pathlib import Path
import tempfile
import unittest
import shutil
import subprocess

from scripts import profiles, stock_extract
from test_module_compatibility import SHELL

@unittest.skipUnless(SHELL, "POSIX shell required")
class UniversalTests(unittest.TestCase):
    def make_package(self, root):
        stages={}
        for name in profiles.available():
            cfg=profiles.load(name)
            stage=root/name
            profiles.stage_module(stage,cfg,profiles.resolve_native(stock_extract.SPEC["files"],cfg))
            # Stub only the downstream install; preserve the real device gates.
            (stage/"customize.sh").write_text("echo selected-install\nREPLACE=selected\n","utf8",newline="\n")
            (stage/"common.txt").write_text("common","utf8")
            (stage/"different.txt").write_text(name,"utf8")
            if cfg["extract_jni"]:
                (stage/"legacy-only.txt").write_text("legacy","utf8")
            stages[name]=stage
        out=root/"universal"
        profiles.compose_universal(stages,out)
        return out

    def invoke(self, out, sdk, kernel="4.9.337", rtb="u:object_r:camera_prop:s0"):
        script=r'''MODPATH=$1
BOOTMODE=true
sdk=$2
kernel=$3
rtb=$4
getprop() {
    case "$1" in
      ro.board.platform) echo sdm845 ;;
      ro.build.version.sdk) echo "$sdk" ;;
      ro.product.model) echo ONEPLUS A6013 ;;
      -Z) echo "$rtb" ;;
      *) echo fajita ;;
    esac
}
uname() { echo "$kernel"; }
abort() { echo "$*"; exit 1; }
ui_print() { echo "$*"; }
. "$MODPATH/customize.sh"
[ "$REPLACE" = selected ]
'''
        return subprocess.run([SHELL,"-c",script,"test",out.as_posix(),str(sdk),kernel,rtb],capture_output=True,text=True,timeout=30)

    def test_select_each_profile_and_keep_one_feed(self):
        for sdk,kernel,name in ((35,"4.9.337","android-15-kernel49"),(37,"4.19.325","android-17-kernel419")):
            with self.subTest(sdk=sdk), tempfile.TemporaryDirectory() as tmp:
                out=self.make_package(Path(tmp))
                self.assertEqual((out/"common.txt").read_text(),"common")
                self.assertFalse((out/"different.txt").exists())
                result=self.invoke(out,sdk,kernel)
                self.assertEqual(result.returncode,0,result.stdout+result.stderr)
                self.assertIn("selected-install",result.stdout)
                self.assertFalse((out/"variants").exists())
                self.assertEqual((out/"different.txt").read_text(),name)
                self.assertEqual((out/"compatibility-profile").read_text().strip(),name)
                self.assertEqual((out/"legacy-only.txt").exists(),sdk==35)
                self.assertIn("/module/update.json",(out/"module.prop").read_text())
                self.assertEqual((out/"check-app-native.sh").exists(),sdk==35)

    def test_reject_unsupported_and_ambiguous(self):
        for sdk,kernel,rtb in ((36,"4.9.337","u:object_r:camera_prop:s0"),(35,"4.19.325","u:object_r:camera_prop:s0"),(35,"4.9.337","wrong")):
            with self.subTest(sdk=sdk,kernel=kernel,rtb=rtb), tempfile.TemporaryDirectory() as tmp:
                out=self.make_package(Path(tmp))
                r=self.invoke(out,sdk,kernel,rtb)
                self.assertNotEqual(r.returncode,0)
                self.assertFalse((out/"different.txt").exists())
                self.assertIn("Unsupported",r.stdout)
        with tempfile.TemporaryDirectory() as tmp:
            out=self.make_package(Path(tmp))
            shutil.copytree(out/"variants/android-15-kernel49",out/"variants/duplicate")
            r=self.invoke(out,35)
            self.assertNotEqual(r.returncode,0)
            self.assertIn("Ambiguous",r.stdout)

    def test_reject_corrupt_selected_payload(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=self.make_package(Path(tmp))
            (out/"variants/android-15-kernel49/files/different.txt").write_text("tampered")
            r=self.invoke(out,35)
            self.assertNotEqual(r.returncode,0)
            self.assertIn("verification failed",r.stdout)
            self.assertNotIn("selected-install",r.stdout)
