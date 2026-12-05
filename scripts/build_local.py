"""Convenient local builds using explicit user-configured file paths.

The profile is local only. It must not contain key bytes or passwords.
Run from the repository root: python -m scripts.build_local
"""
import argparse
from datetime import datetime
import json
from pathlib import Path
import subprocess
import sys

from scripts import profiles

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PROFILE = ROOT / ".keys" / "local-build.json"
OPTIONS = {
    "signing_key": "--signing-key",
    "signing_password_file": "--signing-password-file",
    "signing_alias": "--signing-alias",
    "jdk": "--jdk", "jadx": "--jadx", "sdk": "--sdk",
    "stock": "--stock",
    "cache": "--cache",
    "hfr_ndk": "--hfr-ndk",
}


def command(profile, output, online=False, target=profiles.UNIVERSAL):
    if not isinstance(profile, dict) or set(profile) - OPTIONS.keys():
        raise ValueError("Unknown local profile field; use file paths only")
    if any(not isinstance(value, str) or not value.strip() for value in profile.values()):
        raise ValueError("Local profile values must be nonempty strings")
    if not profile.get("signing_key") or not profile.get("signing_password_file"):
        raise ValueError("Provide the existing key and password-file paths; no automatic test-key fallback")
    for name in ("signing_key", "signing_password_file"):
        if not (ROOT / profile[name]).is_file():
            raise ValueError("Missing local profile file: " + name)
    args = [sys.executable, str(ROOT / "build.py"),
            "--online-zip" if online else "--offline", "--output", str(output), "--target", target]
    for name, flag in OPTIONS.items():
        if name in profile:
            args += [flag, profile[name]]
    return args


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", type=Path, default=DEFAULT_PROFILE)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--target", choices=[profiles.UNIVERSAL,*profiles.available()], default=profiles.UNIVERSAL)
    parser.add_argument("--online", action="store_true", help="Allow official OTA and tool downloads")
    args = parser.parse_args()
    try:
        if not args.profile.is_file():
            raise ValueError("Create .keys/local-build.json using the README example first")
        profile = json.loads(args.profile.read_text(encoding="utf-8-sig"))
        output = args.output or ROOT / "dist" / ("OPCamera-local-6-6T-" + args.target + "-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f") + ".zip")
        return subprocess.run(command(profile, output.resolve(), args.online, args.target), cwd=ROOT, check=False).returncode
    except (ValueError, OSError) as exc:
        print("Local build failed:", exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
