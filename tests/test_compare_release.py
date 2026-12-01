import hashlib
import io
import tempfile
import unittest
import zipfile
from pathlib import Path

from scripts.compare_release import compare


def make_apk(content, compression):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=compression) as z:
        z.writestr("classes.dex", content)
    return buf.getvalue()


def make_module(path, apk, native=b"original", bad_manifest=False, extra=False):
    files = {"system/app/test.apk": apk, "system/vendor/lib64/test.so": native}
    if extra:
        files["extra.txt"] = b"unexpected"
    manifest = "".join(hashlib.sha256(v).hexdigest() + "  " + k + "\n"
                       for k, v in sorted(files.items()))
    if bad_manifest:
        manifest = "0" + manifest[1:] if manifest[0] != "0" else "1" + manifest[1:]
    with zipfile.ZipFile(path, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)
        z.writestr("SHA256SUMS.txt", manifest)


class ReleaseComparisonTests(unittest.TestCase):
    def test_equal_contents_different_containers(self):
        with tempfile.TemporaryDirectory() as d:
            a, b = Path(d) / "a.zip", Path(d) / "b.zip"
            make_module(a, make_apk(b"payload", zipfile.ZIP_STORED))
            make_module(b, make_apk(b"payload", zipfile.ZIP_DEFLATED))
            self.assertEqual(compare(a, b), (1, 1, 1))

    def test_reject_different_contents_and_bad_manifest(self):
        with tempfile.TemporaryDirectory() as d:
            a, b = Path(d) / "a.zip", Path(d) / "b.zip"
            apk = make_apk(b"payload", zipfile.ZIP_STORED)
            make_module(a, apk)
            for kwargs, error in [
                ({"native": b"changed"}, "Module payload differs"),
                ({"bad_manifest": True}, "Checksum mismatch"),
                ({"extra": True}, "Module entry sets differ"),
            ]:
                with self.subTest(kwargs=kwargs):
                    make_module(b, apk, **kwargs)
                    with self.assertRaisesRegex(ValueError, error):
                        compare(a, b)
            make_module(b, make_apk(b"changed", zipfile.ZIP_DEFLATED))
            with self.assertRaisesRegex(ValueError, "APK payload differs"):
                compare(a, b)


if __name__ == "__main__":
    unittest.main()
