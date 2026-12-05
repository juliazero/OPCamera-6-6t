import json
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SYSTEM_PATH = "/system/app/OnePlusCamera/OnePlusCamera.apk"


class SystemAppTests(unittest.TestCase):
    def test_system_apk_destinations(self):
        cfg = json.loads((ROOT / "oxygenos-apks.json").read_text("utf8"))
        self.assertEqual(set(cfg), {SYSTEM_PATH.lstrip("/"), "system/app/OnePlusCameraService/OnePlusCameraService.apk"})
        self.assertEqual(cfg[SYSTEM_PATH.lstrip("/")]["stock_path"], "OnePlusCamera.apk")

    def test_boot_and_broker_validate_system_app(self):
        boot = (ROOT / "module/boot-status.sh").read_text("utf8")
        broker = (ROOT / "module/identity-supervisor.sh").read_text("utf8")
        for script in (boot, broker):
            self.assertIn(SYSTEM_PATH, script)
            self.assertIn("@APK_SHA256@", script)
            self.assertIn("list packages -s --user 0", script)
            self.assertNotIn("pm install", script)
            self.assertNotIn("pm uninstall", script)
        self.assertIn('--uid "$uid" -U', broker)
        self.assertIn("@SERVICE_APK_SHA256@", boot)
        self.assertIn("com.oneplus.camera.service", boot)
        self.assertIn('@SERVICE_APK_SHA256@', broker)
        self.assertIn('export CLASSPATH="$SERVICE_APK"', broker)
        self.assertNotIn('broker.jar', broker)
        self.assertIn('verify_service || return 1', broker)
        self.assertIn('verify_service || {', broker)

    def test_packaged_apk_hash_bindings(self):
        import tempfile
        from build import validate_apk_hash_bindings
        camera="a"*64
        service="b"*64
        manifest={SYSTEM_PATH.lstrip("/"):camera,
                  "system/app/OnePlusCameraService/OnePlusCameraService.apk":service}
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            for name in ("boot-status.sh","identity-supervisor.sh"):
                (root/name).write_text(camera+" "+service,encoding="ascii")
            validate_apk_hash_bindings(root,manifest)
            (root/"boot-status.sh").write_text("c"*64+" "+service,encoding="ascii")
            with self.assertRaises(ValueError):
                validate_apk_hash_bindings(root,manifest)
            (root/"boot-status.sh").write_text(camera+" "+service+" @APK_SHA256@",encoding="ascii")
            with self.assertRaises(ValueError):
                validate_apk_hash_bindings(root,manifest)

    def test_embedded_broker(self):
        cfg = json.loads((ROOT / "oxygenos-apks.json").read_text("utf8"))
        service = cfg["system/app/OnePlusCameraService/OnePlusCameraService.apk"]
        self.assertTrue(service["embed_broker"])
        meta = json.loads((ROOT / "patches/common/smali/IdentityBroker/classes/metadata.json").read_text("utf8"))
        self.assertEqual(service["entries"]["classes2.dex"], meta["output_sha256"])
        self.assertTrue(all(n in service["entries"] for n in ("classes3.dex", "classes4.dex")))
        self.assertNotIn("broker.jar", (ROOT / "module/customize.sh").read_text("utf8"))

    def test_stale_identity_requires_idle_camera_service(self):
        patch = (ROOT / "patches/common/smali/IdentityBroker/classes/identity/IdentityBroker.smali.patch").read_text("utf8")
        acquire = patch[patch.index("+    :identity"):patch.index("+    :socket_close")]
        self.assertIn("getPackageName()", acquire)
        self.assertLess(acquire.index("cameraServiceIdle()Z"), acquire.index("createNewFile()Z"))
        self.assertIn("if-eqz v2,:close", acquire)
        idle = patch[patch.index("+.method private static cameraServiceIdle()Z"):]
        self.assertIn("Active Camera Clients:", idle)
        self.assertIn('const-string v4,"[]"', idle)
        self.assertIn("goto :loop", idle)
        self.assertIn("waitFor()I", idle)
        self.assertIn("if-nez v7,:done", idle)

    def test_installer_does_not_remove_user_apps(self):
        install = (ROOT / "module/customize.sh").read_text("utf8")
        check = (ROOT / "module/check-camera-package.sh").read_text("utf8")
        self.assertIn('check-camera-package.sh', install)
        self.assertIn(SYSTEM_PATH, check)
        self.assertIn('cmp -s "$PREVIOUS$dest" "$active"', check)
        self.assertIn('pm list packages -u -f --user 0', check)
        self.assertIn('REPLACE="$REPLACE $1"', check)
        self.assertIn('rom-camera-replacements.txt', check)
        self.assertNotIn('pm uninstall', install + check)
        self.assertNotIn('pm clear', install + check)
