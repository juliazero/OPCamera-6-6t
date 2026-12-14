"""Regression tests for staging the pinned HFR shim and donor."""
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from scripts import hfr_native, profiles, stock_extract

class HfrNativeTests(unittest.TestCase):
    def test_ndk_host_discovery(self):
        for system, host, compiler in (
            ("Windows", "windows-x86_64", "clang.exe"),
            ("Linux", "linux-x86_64", "clang"),
            ("Darwin", "darwin-x86_64", "clang"),
        ):
            with self.subTest(system=system), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp).resolve()
                llvm = root / "toolchains/llvm/prebuilt" / host
                (llvm / "bin").mkdir(parents=True)
                (llvm / "sysroot").mkdir()
                (llvm / "bin" / compiler).touch()
                with patch.object(hfr_native.platform, "system", return_value=system):
                    self.assertEqual(hfr_native.locate_ndk(root), llvm)
                    self.assertEqual(hfr_native.locate_ndk(llvm), llvm)
                    self.assertEqual(hfr_native.host_compiler(), (host, compiler))

    def test_manifest_binds_verified_shim_and_donor(self):
        manifest = {}
        cfg = profiles.load("android-15-kernel49")
        for line in profiles.native_manifest(profiles.resolve_native(stock_extract.SPEC["files"], cfg), cfg).splitlines():
            path, digest = line.split()
            manifest[path] = digest
        self.assertEqual(len(manifest), 7)
        self.assertEqual(manifest["vendor/lib/hw/camera.qcom.so"],
                         hfr_native.SHIM_SHA)
        self.assertEqual(manifest["vendor/lib/hw/camera.qcom.stock.so"],
                         hfr_native.DONOR_SHA)

    def test_stage_rejects_unexpected_donor_and_preserves_valid_original(self):
        with tempfile.TemporaryDirectory() as tmp:
            stage = Path(tmp)
            folder = stage / "system/vendor/lib/hw"
            folder.mkdir(parents=True)
            original = folder / "camera.qcom.so"
            original.write_bytes(b"donor")
            with self.assertRaises(ValueError):
                hfr_native.stage(stage)
            self.assertEqual(original.read_bytes(), b"donor")
            def compile_stub(output, ndk):
                output.write_bytes(b"shim")
            with patch.object(hfr_native, "DONOR_SHA", hashlib.sha256(b"donor").hexdigest()), patch.object(hfr_native, "build", side_effect=compile_stub):
                hfr_native.stage(stage, Path("ndk"))
            self.assertEqual(original.read_bytes(), b"shim")
            self.assertEqual((folder / "camera.qcom.stock.so").read_bytes(), b"donor")
