"""Regression tests for the shared, read-only runtime audit."""
from pathlib import Path
import subprocess
import unittest
from test_module_compatibility import SHELL

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "module/check-runtime.sh"

@unittest.skipUnless(SHELL, "POSIX shell required")
class RuntimeReadinessTests(unittest.TestCase):
    def shell(self, script, *args):
        return subprocess.run([SHELL, "-c", script, "test", *args],
                              capture_output=True, text=True, timeout=10)

    def test_hidl_parser_rejects_dead_or_declared_provider(self):
        lines = SCRIPT.read_text("utf8").splitlines()
        parser = next(l.strip() for l in lines if l.strip().startswith('provider="$(printf'))
        for state, pid, expected in (("alive", "123", "123"), ("registered;dead", "123", ""),
                                      ("declared", "N/A", ""), ("alive", "N/A", "")):
            with self.subTest(state=state, pid=pid):
                row = f"android.hardware.camera.provider@2.4::ICameraProvider/legacy/0 {pid} {state}"
                r = self.shell('hals="$1"\n'+parser+'\nprintf "%s" "$provider"', row)
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual(r.stdout, expected)

    def test_view_checks_bytes_and_expected_context(self):
        source = SCRIPT.read_text("utf8")
        start = source.index("check_view() {")
        end = source.index("# The vendor HAL", start)
        harness = r'''fail() { echo "$*"; exit 1; }
cmp() { [ "$1" = "-s" ] && [ "$mismatch" = no ]; }
ls() {
    case "$2" in /proc/*) echo "$process_context" ;; *) echo "$global_context" ;; esac
}
mismatch=$1; global_context=$2; process_context=$3
'''
        for mismatch, global_context, process_context, valid in (
            ("no", "u:object_r:vendor_file:s0", "u:object_r:vendor_file:s0", True),
            ("yes", "u:object_r:vendor_file:s0", "u:object_r:vendor_file:s0", False),
            ("no", "u:object_r:vendor_file:s0", "u:object_r:system_file:s0", False),
            ("no", "u:object_r:system_file:s0", "u:object_r:system_file:s0", False),
            ("no", "", "", False),
        ):
            with self.subTest(mismatch=mismatch, global_context=global_context, process_context=process_context):
                r = self.shell(harness+source[start:end]+'\ncheck_view 123 /vendor/lib/hw/camera.qcom.so', mismatch, global_context, process_context)
                self.assertEqual(r.returncode == 0, valid, r.stdout+r.stderr)

    def test_both_profiles_use_audit_before_broker(self):
        for base in (ROOT/"module", ROOT/"profiles/module-overlays/android-15-kernel49"):
            boot = (base/"boot-status.sh").read_text("utf8")
            self.assertLess(boot.index('sh "$D/check-runtime.sh"'), boot.index('exec /system/bin/sh "$D/identity-supervisor.sh"'))
            self.assertIn("check-runtime.sh", (base/"customize.sh").read_text("utf8"))
        self.assertNotIn("am start", SCRIPT.read_text("utf8"))
        self.assertNotIn("dumpsys", SCRIPT.read_text("utf8"))


    def test_exact_process_discovery(self):
        source=SCRIPT.read_text("utf8")
        start=source.index("find_process() {")
        end=source.index("\ni=0",start)
        block=source[start:end].replace("/system/bin/ps","ps")
        for rows, expected in (
            ("PID NAME\n1043 zygote64\n1044 zygote\n2515 webview_zygote", "1043"),
            ("PID NAME\n1044 zygote\n2515 webview_zygote", ""),
            ("PID NAME\n1043 zygote64\n1234 zygote64", ""),
        ):
            r=self.shell('rows="$1"\nps() { printf "%s\\n" "$rows"; }\n'+block+'\nfind_process zygote64',rows)
            self.assertEqual(r.stdout.strip(),expected)
            self.assertEqual(r.returncode==0,bool(expected))
