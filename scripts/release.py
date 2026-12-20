"""Use module.prop as the source of build and release versions."""

import argparse
from datetime import date
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]
MODULE_PROP = ROOT / "module" / "module.prop"
CHANGELOG = MODULE_PROP.with_name("CHANGELOG.md")
UPDATE_FEED = MODULE_PROP.with_name("update.json")
VERSION_PATTERN = r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)"
UPDATE_URL = re.compile(r"https://raw\.githubusercontent\.com/([\w.-]+/[\w.-]+)/main/module/update\.json", re.ASCII)
UNRELEASED = re.compile(r"^## Unreleased[ \t]*$", re.MULTILINE)
RELEASE_CERT = "2a76a64abdf94dee86ad94d2497643b19d68aba590f2a3ae333ec95f744d206d"


def version_parts(version):
    match = re.fullmatch(VERSION_PATTERN, version)
    if match is None:
        raise ValueError("Version must use MAJOR.MINOR.PATCH, for example 1.0.3.")
    return tuple(map(int, match.groups()))


def properties(text):
    return dict(line.split("=", 1) for line in text.splitlines() if "=" in line and not line.startswith("#"))


def version_code(value):
    if not value.isascii() or not value.isdecimal() or not 0 < int(value) <= 2_147_483_647:
        raise ValueError("versionCode must be a positive 32-bit integer.")
    return int(value)


def read_metadata(path=MODULE_PROP):
    data = properties(path.read_text(encoding="utf8"))
    if data["version"]=="" and data["versionCode"]=="0":
        return data
    version_parts(data["version"])
    version_code(data["versionCode"])
    return data


def zip_name(version):
    if version != "dev":version_parts(version)
    return f"OPCamera-v{version}-6-6T.zip"


def release_version(current, code, mode, custom, previous):
    if bool(custom) != (mode == "custom"):
        raise ValueError("Enter a version only when the custom option is selected.")
    parts = version_parts(current)
    if mode == "custom":
        if version_parts(custom) <= parts:
            raise ValueError("The custom version must be higher than module.prop. Use current for an edited version.")
        version = custom
    elif mode == "current":
        version = current
    else:
        major, minor, patch = max(parts, version_parts(previous[0])) if previous else parts
        version = {
            "patch": f"{major}.{minor}.{patch + 1}",
            "minor": f"{major}.{minor + 1}.0",
            "major": f"{major + 1}.0.0",
        }[mode]
    if previous is not None:
        previous_version, previous_code = previous
        if version_parts(version) <= version_parts(previous_version):
            raise ValueError(f"Release v{previous_version} already exists. Choose a higher version.")
    else:
        previous_code = 0
    if mode != "current":
        code = max(code, previous_code) + 1
    if code <= previous_code:
        raise ValueError(f"Set versionCode above {previous_code} in module.prop.")
    return version, version_code(str(code))


def latest_tag_version():
    tags = subprocess.check_output(["git", "tag", "--list", "v*"], cwd=ROOT, text=True).splitlines()
    versions = [tag[1:] for tag in tags if re.fullmatch(VERSION_PATTERN, tag[1:])]
    if not versions:
        return None
    latest = max(versions, key=version_parts)
    text = subprocess.check_output(
        ["git", "show", f"v{latest}:module/module.prop"], cwd=ROOT, encoding="utf8",
    )
    return latest, version_code(properties(text)["versionCode"])


def resolve(mode, custom):
    meta = read_metadata()
    previous = latest_tag_version()
    if not meta["version"]:
        if previous is not None:raise ValueError("Missing released module metadata")
        if mode=="current":raise ValueError("Choose a bump or custom version for the first release")
        if bool(custom)!=(mode=="custom"):raise ValueError("Enter custom version only in custom mode")
        version=custom if mode=="custom" else "1.0.0"
        if version_parts(version)==(0,0,0):raise ValueError("Version must be positive")
        code=1
    else:
        version, code = release_version(meta["version"], version_code(meta["versionCode"]), mode, custom, previous)
    lines = MODULE_PROP.read_text(encoding="utf8").splitlines()
    values = {"version": version, "versionCode": str(code), "name": f"OPCamera v{version}"}
    for name, value in values.items():
        lines = [f"{name}={value}" if line.startswith(f"{name}=") else line for line in lines]
    MODULE_PROP.write_text("\n".join(lines)+"\n", encoding="utf8", newline="\n")
    return version, code


def promote_changelog(version, release_date):
    original = CHANGELOG.read_text(encoding="utf8")
    updated = UNRELEASED.sub(f"## {version} — {release_date.isoformat()}", original, count=1)
    if updated != original:
        CHANGELOG.write_text(updated, encoding="utf8", newline="\n")


def release_commits(previous_version):
    """Return commits that change something other than release metadata."""
    revisions = f"v{previous_version}..HEAD" if previous_version else "HEAD"
    output = subprocess.check_output(
        [
            "git", "log", "--reverse", "--full-history", "--format=%H%x09%s", revisions,
            "--", ".", ":(exclude)module/CHANGELOG.md",
            ":(exclude)module/module.prop", ":(exclude)module/update.json",
        ],
        cwd=ROOT, encoding="utf8",
    )
    return [tuple(line.split("\t", 1)) for line in output.splitlines() if line]


def complete_changelog(version, release_date, commits, repository):
    """Keep curated notes and add links to commits that were not documented."""
    text = CHANGELOG.read_text(encoding="utf8")
    pattern = rf"^## {re.escape(version)}(?:[ \t]+[^\r\n]*)?$"
    heading = re.search(pattern, text, re.MULTILINE)
    if heading is None:
        top = re.search(r"^# Changelog[ \t]*$", text, re.MULTILINE)
        if top is None:
            raise ValueError("Changelog heading not found.")
        text = (
            text[:top.end()] + f"\n\n## {version} \u2014 {release_date.isoformat()}\n"
            + text[top.end():]
        )
        heading = re.search(pattern, text, re.MULTILINE)
    next_heading = re.search(r"^## ", text[heading.end():], re.MULTILINE)
    end = heading.end() + next_heading.start() if next_heading else len(text)
    section = text[heading.end():end].strip()
    links = re.findall(r"/commit/([0-9a-f]{7,40})(?![0-9a-f])", section, re.IGNORECASE)
    additions = [
        f"- {subject.rstrip('.')}. ([{sha[:7]}](https://github.com/{repository}/commit/{sha}))"
        for sha, subject in commits
        if not any(sha.startswith(link.lower()) for link in links)
    ]
    if additions or not section:
        body = "\n".join(filter(None, [section, *additions]))
        if not body:
            body = "- No code changes since the previous release."
        text = text[:heading.end()] + "\n\n" + body + "\n\n" + text[end:]
    CHANGELOG.write_text(text.rstrip() + "\n", encoding="utf8", newline="\n")


def release_notes(changelog, version):
    heading = re.search(rf"^## {re.escape(version)}(?:[ \t]+[^\r\n]*)?$", changelog, re.MULTILINE)
    if heading is None:
        return ""
    return re.split(r"^## ", changelog[heading.end():], maxsplit=1, flags=re.MULTILINE)[0].strip()


def format_release_notes(changes):
    instructions = "https://github.com/juliazero/OPCamera-6-6t/blob/main/README.md#installation"
    body = changes or "See the attached changelog."
    return f"## Changelog\n\n{body}\n\n[Installation instructions]({instructions})\n"


def check_key(key, password):
    cert = subprocess.check_output([
        "keytool", "-exportcert", "-alias", "opcamera", "-storetype", "PKCS12",
        "-keystore", str(key), "-storepass:file", str(password),
    ])
    if hashlib.sha256(cert).hexdigest() != RELEASE_CERT:
        raise ValueError("The key does not match the published OPCamera signing certificate.")


def update_data(meta):
    match = UPDATE_URL.fullmatch(meta["updateJson"])
    if not match:
        raise ValueError("module.prop must point to module/update.json on GitHub main.")
    version = meta["version"]
    release_url = f"https://github.com/{match[1]}/releases/download/v{version}"
    return {
        "version": version,
        "versionCode": version_code(meta["versionCode"]),
        "zipUrl": f"{release_url}/{zip_name(version)}",
        "changelog": f"{release_url}/CHANGELOG.md",
    }


def write_update(path, data):
    path.write_text(json.dumps(data, indent=2)+"\n", encoding="utf8", newline="\n")


def make_assets(directory):
    meta = read_metadata()
    package = zip_name(meta["version"])
    with zipfile.ZipFile(directory / package) as archive:
        module_prop = archive.read("module.prop")
        changelog = archive.read("CHANGELOG.md")
    if properties(module_prop.decode("utf8")) != meta:
        raise ValueError("The module ZIP metadata differs from module.prop.")
    text = changelog.decode("utf8")
    if UNRELEASED.search(text):
        raise ValueError("The module ZIP contains an Unreleased changelog section.")
    write_update(directory / "update.json", update_data(meta))
    (directory / "module.prop").write_bytes(module_prop)
    (directory / "CHANGELOG.md").write_bytes(changelog)
    notes = format_release_notes(release_notes(text, meta["version"]))
    (directory / "release-notes.md").write_text(notes, encoding="utf8", newline="\n")


def sync_feed(tag):
    if not tag.startswith("v"):
        raise ValueError("Expected a version tag such as v1.0.3.")
    version = tag[1:]
    version_parts(version)
    text = subprocess.check_output(
        ["git", "show", f"refs/tags/{tag}:module/module.prop"], cwd=ROOT, encoding="utf8",
    )
    meta = properties(text)
    if meta["version"] != version:
        raise ValueError("The tagged module.prop version differs from the published release tag.")
    data = update_data(meta)
    current = json.loads(UPDATE_FEED.read_text(encoding="utf8"))
    if current == data:
        return
    if data["versionCode"] <= current["versionCode"]:
        raise ValueError("The published versionCode must be newer than the current update feed.")
    write_update(UPDATE_FEED, data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prepare = commands.add_parser("prepare")
    prepare.add_argument("--bump", choices=["current", "patch", "minor", "major", "custom"], required=True)
    prepare.add_argument("--version", default="")
    assets = commands.add_parser("assets")
    assets.add_argument("directory", type=Path)
    feed = commands.add_parser("sync-feed")
    feed.add_argument("tag")
    verify = commands.add_parser("check-key")
    verify.add_argument("key", type=Path)
    verify.add_argument("password", type=Path)
    args = parser.parse_args()
    if args.command == "prepare":
        version, code = resolve(args.bump, args.version)
        promote_changelog(version, date.today())
        previous = latest_tag_version()
        repository = UPDATE_URL.fullmatch(read_metadata()["updateJson"])
        if repository is None:
            raise ValueError("Invalid update URL for changelog links.")
        complete_changelog(
            version, date.today(), release_commits(previous[0] if previous else None),
            repository[1],
        )
        values = f"version={version}\nversion_code={code}\nzip_name={zip_name(version)}\n"
        if os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf8", newline="\n") as output:
                output.write(values)
        print(values, end="")
    elif args.command == "assets":
        make_assets(args.directory)
    elif args.command == "sync-feed":
        sync_feed(args.tag)
    else:
        check_key(args.key, args.password)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError, zipfile.BadZipFile) as exc:
        raise SystemExit(str(exc)) from None
