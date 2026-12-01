"""Compare two module ZIPs without requiring the same APK signing key."""
import argparse
import hashlib
import io
import sys
import zipfile
from pathlib import Path

MANIFEST = "SHA256SUMS.txt"


def entries(z):
    names = z.namelist()
    if len(names) != len(set(names)):
        raise ValueError("Duplicate ZIP entries")
    if z.testzip() is not None:
        raise ValueError("ZIP CRC failure")
    return set(names)


def verify_manifest(z, names):
    if MANIFEST not in names:
        raise ValueError("Missing SHA256SUMS.txt")
    expected = {}
    for line in z.read(MANIFEST).decode("utf-8").splitlines():
        digest, name = line.split("  ", 1)
        if name in expected or len(digest) != 64:
            raise ValueError("Invalid checksum manifest")
        expected[name] = digest
    if set(expected) != names - {MANIFEST}:
        raise ValueError("Checksum manifest entry mismatch")
    for name, digest in expected.items():
        if hashlib.sha256(z.read(name)).hexdigest() != digest:
            raise ValueError("Checksum mismatch: " + name)


def compare(reference, candidate):
    """Return counts of identical APK entries and non-APK payloads.

    APK signing blocks and ZIP container metadata are deliberately excluded.
    Both module checksum manifests are verified separately.
    """
    apk_entries = native_and_other = apks = 0
    with zipfile.ZipFile(reference) as a, zipfile.ZipFile(candidate) as b:
        names = entries(a)
        if names != entries(b):
            raise ValueError("Module entry sets differ")
        verify_manifest(a, names)
        verify_manifest(b, names)
        for name in sorted(names - {MANIFEST}):
            x, y = a.read(name), b.read(name)
            if name.endswith(".apk"):
                with zipfile.ZipFile(io.BytesIO(x)) as ax, zipfile.ZipFile(io.BytesIO(y)) as ay:
                    members = entries(ax)
                    if members != entries(ay):
                        raise ValueError("APK entry sets differ: " + name)
                    for member in sorted(members):
                        if ax.read(member) != ay.read(member):
                            raise ValueError(f"APK payload differs: {name}!{member}")
                    apk_entries += len(members)
                    apks += 1
            else:
                if x != y:
                    raise ValueError("Module payload differs: " + name)
                native_and_other += 1
    return apks, apk_entries, native_and_other


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args()
    try:
        apks, apk_entries, other = compare(args.reference, args.candidate)
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        print("Comparison failed:", exc, file=sys.stderr)
        return 1
    print(f"PASS: {apks} APKs, {apk_entries} identical APK entries, "
          f"{other} identical non-APK payloads; both checksum manifests valid.")
    print("APK signatures are not compared; verify them separately with apksigner.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
