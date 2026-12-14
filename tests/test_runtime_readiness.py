"""Prevent a redundant runtime audit from blocking the identity broker."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class RuntimeReadinessTests(unittest.TestCase):
    def test_both_profiles_start_broker_after_essential_checks(self):
        for base in (ROOT / "module", ROOT / "profiles/module-overlays/android-15-kernel49"):
            boot = (base / "boot-status.sh").read_text("utf8")
            installer = (base / "customize.sh").read_text("utf8")
            self.assertNotIn("check-runtime.sh", boot)
            self.assertNotIn("check-runtime.sh", installer)
            broker = boot.index('exec /system/bin/sh "$D/identity-supervisor.sh"')
            for check in ('check-native.sh" output', 'service check media.camera', 'getenforce', '@APK_SHA256@', '@SERVICE_APK_SHA256@'):
                self.assertLess(boot.index(check), broker)
            self.assertNotIn("lshal", boot)
            self.assertNotIn("/proc/$", boot)
        self.assertFalse((ROOT / "module/check-runtime.sh").exists())

    def test_identity_authentication_retained(self):
        script = (ROOT / "module/identity-supervisor.sh").read_text("utf8")
        for check in ("@APK_SHA256@", "@SERVICE_APK_SHA256@", "UID ownership mismatch", "verify_service", "flock -n", "@opcamera.fajita.identity.v5"):
            self.assertIn(check, script)
