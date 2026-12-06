"""Profile selection and isolation regressions."""
import copy
from pathlib import Path
import tempfile
import unittest

from scripts import profiles, stock_extract

class ProfileTests(unittest.TestCase):
    def test_selection_rejects_unvalidated_sdk(self):
        self.assertEqual(profiles.select(), "universal")
        self.assertEqual(profiles.select(sdk=35), "android-15-kernel49")
        self.assertEqual(profiles.select(sdk=37), "android-17-kernel419")
        for args in ({"sdk": 36}, {"target": "android-16"}, {"target": "android-17-kernel419", "sdk": 35}):
            with self.assertRaises(ValueError):
                profiles.select(**args)

    def test_layer_isolation(self):
        base = copy.deepcopy(stock_extract.APKS)
        a15 = profiles.load("android-15-kernel49")
        a17 = profiles.load("android-17-kernel419")
        self.assertEqual(profiles.resolve_apks(base, a17), base)
        resolved = profiles.resolve_apks(base, a15)
        for apk, cfg in base.items():
            for n, h in cfg["entries"].items():
                if n != "classes32.dex":
                    self.assertEqual(resolved[apk]["entries"][n], h)
        cam = "system/app/OnePlusCamera/OnePlusCamera.apk"
        self.assertNotEqual(resolved[cam]["entries"]["classes32.dex"], base[cam]["entries"]["classes32.dex"])
        self.assertEqual(base, stock_extract.APKS)
        bad = copy.deepcopy(base)
        bad[cam]["entries"]["classes32.dex"] = "0"*64
        with self.assertRaises(ValueError):
            profiles.resolve_apks(bad, a15)

    def test_update_feed_and_native_isolation(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in profiles.available():
                cfg = profiles.load(name)
                dest = Path(tmp) / name
                rows = profiles.resolve_native(stock_extract.SPEC["files"], cfg)
                profiles.stage_module(dest, cfg, rows)
                profiles.configure_metadata(dest, cfg)
                prop = (dest / "module.prop").read_text("utf8")
                manifest = (dest / "blob-allowed-hashes.txt").read_text("ascii")
                self.assertIn("/module/update.json", prop)
                self.assertFalse((dest / "update-android15.json").exists())
                self.assertEqual("camera.qcom.stock.so" in manifest, cfg["hfr_shim"])
                self.assertEqual((dest / "check-app-native.sh").exists(), cfg["extract_jni"])
                self.assertFalse((dest / "update.json").exists())
                self.assertEqual(len(manifest.splitlines()), 7 if cfg["hfr_shim"] else 6)
        self.assertNotEqual(profiles.zip_name("1.0.3", "android-15-kernel49"), profiles.zip_name("1.0.3", "android-17-kernel419"))
