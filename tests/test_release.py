from datetime import date
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from scripts import release


class ReleaseTests(unittest.TestCase):
    def test_initial_release(self):
        with tempfile.TemporaryDirectory() as tmp:
            prop=Path(tmp)/"module.prop"
            prop.write_text("version=\nversionCode=0\n",encoding="utf8")
            with patch.object(release,"MODULE_PROP",prop), patch.object(release,"read_metadata",return_value={"version":"","versionCode":"0"}), patch.object(release,"latest_tag_version",return_value=None):
                self.assertEqual(release.resolve("patch",""),("1.0.0",1))
                self.assertIn("version=1.0.0",prop.read_text("utf8"))

    def test_version_selection_and_monotonic_code(self):
        previous = ("1.0.2", 112)
        cases = (
            ("patch", "", ("1.0.3", 113)),
            ("minor", "", ("1.1.0", 113)),
            ("major", "", ("2.0.0", 113)),
            ("custom", "1.5.4", ("1.5.4", 113)),
        )
        for mode, custom, expected in cases:
            with self.subTest(mode=mode):
                self.assertEqual(release.release_version("1.0.2", 112, mode, custom, previous), expected)
        self.assertEqual(release.release_version("1.2.0", 125, "current", "", previous), ("1.2.0", 125))
        self.assertEqual(release.release_version("1.2.0", 110, "patch", "", previous), ("1.2.1", 113))
        for args in (
            ("1.0.2", 112, "current", "", previous),
            ("1.0.3", 112, "current", "", previous),
            ("1.0.3", 113, "custom", "1.0.1", previous),
            ("1.0.3", 113, "custom", "1.1", previous),
            ("1.0.3", 113, "patch", "2.0.0", previous),
        ):
            with self.subTest(args=args), self.assertRaises(ValueError):
                release.release_version(*args)

    def test_native_header_tracks_release_version(self):
        for mode, expected in (("current", "1.0.4"), ("patch", "1.0.5")):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as tmp:
                metadata = Path(tmp)/"module.prop"
                metadata.write_text("id=opcamera_6_6t\nname=OPCamera v1.0.0\nversion=1.0.4\nversionCode=5\n", encoding="utf8")
                with patch.object(release, "MODULE_PROP", metadata), patch.object(release, "read_metadata", side_effect=lambda: release.properties(metadata.read_text(encoding="utf8"))), patch.object(release, "latest_tag_version", return_value=None):
                    version, _ = release.resolve(mode, "")
                self.assertEqual(version, expected)
                self.assertEqual(release.properties(metadata.read_text(encoding="utf8"))["name"], f"OPCamera v{expected}")

    def test_artifact_metadata(self):
        meta = {**release.read_metadata(), "version": "1.0.3", "versionCode": "113"}
        version = meta["version"]
        package = release.zip_name(version)
        changelog = f"# Changelog\n\n## {version} — 2026-11-28\n\n- Current change\n\n## 0.0.1\n\n- Older change\n"
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            bundle = folder / package
            with zipfile.ZipFile(bundle, "w") as archive:
                archive.writestr("module.prop", "".join(f"{k}={v}\n" for k,v in meta.items()))
                archive.writestr("CHANGELOG.md", changelog)
            with patch.object(release, "read_metadata", return_value=meta):
                release.make_assets(folder)
            self.assertEqual(json.loads((folder / "update.json").read_text(encoding="utf8")), release.update_data(meta))
            self.assertEqual((folder / "CHANGELOG.md").read_text(encoding="utf8"), changelog)
            self.assertEqual((folder / "release-notes.md").read_text(encoding="utf8"), "## Changelog\n\n- Current change\n\n[Installation instructions](https://github.com/juliazero/OPCamera-6-6t/blob/main/README.md#installation)\n")
            with patch.object(release, "read_metadata", return_value={**meta, "versionCode": "2147483647"}):
                with self.assertRaisesRegex(ValueError, "differs"):
                    release.make_assets(folder)

    def test_promote_unreleased_changelog(self):
        old = "# Changelog\n\n## Unreleased\n\n- Current change\n\n## 1.0.2\n\n- Older change\n"
        new = old.replace("## Unreleased", "## 1.0.3 — 2026-11-28")
        with tempfile.TemporaryDirectory() as tmp:
            changelog = Path(tmp) / "CHANGELOG.md"
            changelog.write_text(old, encoding="utf8")
            with patch.object(release, "CHANGELOG", changelog):
                release.promote_changelog("1.0.3", date(2026, 11, 28))
                release.promote_changelog("1.0.3", date(2026, 11, 28))
            self.assertEqual(changelog.read_text(encoding="utf8"), new)
            self.assertEqual(release.release_notes(new, "1.0.3"), "- Current change")

    def test_changelog_adds_missing_commits_and_preserves_curated_notes(self):
        old = "# Changelog\n\n## Unreleased\n\n- Curated note ([aaaaaaa](https://github.com/a/b/commit/aaaaaaa))\n\n## 1.2.0\n\n- Historical note\n"
        commits = [("a" * 40, "Already documented"), ("b" * 40, "Missing change")]
        with tempfile.TemporaryDirectory() as tmp:
            changelog = Path(tmp) / "CHANGELOG.md"
            changelog.write_text(old, encoding="utf8")
            with patch.object(release, "CHANGELOG", changelog):
                release.promote_changelog("1.2.1", date(2026, 12, 17))
                release.complete_changelog("1.2.1", date(2026, 12, 17), commits, "a/b")
                text = changelog.read_text(encoding="utf8")
                release.complete_changelog("1.2.1", date(2026, 12, 17), commits, "a/b")
                self.assertEqual(changelog.read_text(encoding="utf8"), text)
                notes = release.release_notes(text, "1.2.1")
                self.assertIn("Curated note", notes)
                self.assertIn("Missing change. ([bbbbbbb](https://github.com/a/b/commit/" + "b" * 40 + "))", notes)
                self.assertNotIn("Already documented", notes)
                self.assertNotIn("Historical note", notes)

    def test_changelog_creates_section_when_unreleased_is_absent(self):
        with tempfile.TemporaryDirectory() as tmp:
            changelog = Path(tmp) / "CHANGELOG.md"
            changelog.write_text("# Changelog\n\n## 1.2.0\n\n- Historical note\n", encoding="utf8")
            with patch.object(release, "CHANGELOG", changelog):
                release.complete_changelog("1.2.1", date(2026, 12, 17), [("c" * 40, "New change")], "a/b")
                text = changelog.read_text(encoding="utf8")
                self.assertIn("New change", release.release_notes(text, "1.2.1"))
                self.assertIn("Historical note", release.release_notes(text, "1.2.0"))

    def test_release_commits_excludes_release_metadata(self):
        with patch.object(release.subprocess, "check_output", return_value="a" * 40 + "\tCode change\n") as git:
            self.assertEqual(release.release_commits("1.2.0"), [("a" * 40, "Code change")])
            args = git.call_args.args[0]
            self.assertIn("v1.2.0..HEAD", args)
            self.assertIn(":(exclude)module/CHANGELOG.md", args)
            self.assertIn(":(exclude)module/module.prop", args)
            self.assertIn(":(exclude)module/update.json", args)

    def test_sync_feed_uses_the_tagged_version(self):
        meta = {**release.read_metadata(), "version": "1.0.3", "versionCode": "113"}
        previous = release.update_data({**meta, "version": "1.0.2", "versionCode": "112"})
        published = release.update_data({**meta, "version": "1.0.3", "versionCode": "113"})
        with tempfile.TemporaryDirectory() as tmp:
            feed = Path(tmp) / "current.json"
            release.write_update(feed, previous)
            setting = f'version=1.0.3\nversionCode=113\nupdateJson={meta["updateJson"]}\n'
            with patch.object(release, "UPDATE_FEED", feed), patch.object(release.subprocess, "check_output", return_value=setting) as git:
                with self.assertRaisesRegex(ValueError, "differs"):
                    release.sync_feed("v1.0.4")
                self.assertEqual(json.loads(feed.read_text()), previous)
                release.sync_feed("v1.0.3")
                release.sync_feed("v1.0.3")
                git.assert_called_with(["git", "show", "refs/tags/v1.0.3:module/module.prop"], cwd=release.ROOT, encoding="utf8")
                self.assertEqual(json.loads(feed.read_text()), published)
                git.return_value = setting.replace("1.0.3", "1.0.2").replace("113", "112")
                with self.assertRaisesRegex(ValueError, "must be newer"):
                    release.sync_feed("v1.0.2")
