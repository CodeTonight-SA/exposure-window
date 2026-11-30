"""The release builder: a reproducible skill zip, a source archive, checksums that match, and release notes."""
import contextlib
import hashlib
import importlib.util
import io
import tempfile
import unittest
import zipfile
from pathlib import Path

from helpers import HAS_GIT, ROOT

from exposure_window import __version__

SPEC = importlib.util.spec_from_file_location("build_release", ROOT / "scripts" / "build_release.py")
br = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(br)
IS_CHECKOUT = HAS_GIT and (ROOT / ".git").exists()


class SkillZipTests(unittest.TestCase):
    def build(self, out: Path) -> Path:
        out.mkdir()
        return br.write_skill_zip(out)

    def test_zip_holds_the_skill_and_its_own_package(self):
        with tempfile.TemporaryDirectory() as tmp:
            names = zipfile.ZipFile(self.build(Path(tmp) / "a")).namelist()
        self.assertIn("exposure-window/SKILL.md", names)
        self.assertIn("exposure-window/scripts/run.py", names)
        self.assertIn("exposure-window/vendor/exposure_window/__init__.py", names)
        self.assertFalse([n for n in names if "__pycache__" in n])

    def test_zip_vendors_every_package_file_but_no_caches(self):
        with tempfile.TemporaryDirectory() as tmp:
            skill, package = Path(tmp) / "skill", Path(tmp) / "exposure_window"
            (package / "__pycache__").mkdir(parents=True)
            skill.mkdir()
            (skill / "SKILL.md").write_text("x", encoding="utf-8")
            (package / "__init__.py").write_text("", encoding="utf-8")
            (package / "data.json").write_text("{}", encoding="utf-8")
            (package / "__pycache__" / "x.cpython-313.pyc").write_bytes(b"")
            names = [name for name, _ in br.skill_entries(skill, package)]
        self.assertEqual(names, ["SKILL.md", "vendor/exposure_window/__init__.py", "vendor/exposure_window/data.json"])

    def test_zip_is_reproducible(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = self.build(Path(tmp) / "a").read_bytes()
            second = self.build(Path(tmp) / "b").read_bytes()
        self.assertEqual(hashlib.sha256(first).hexdigest(), hashlib.sha256(second).hexdigest())


class ReleaseBuildTests(unittest.TestCase):
    @unittest.skipUnless(IS_CHECKOUT, "git archive needs a git checkout")
    def test_checksums_cover_every_file_and_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "dist"
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(br.main(["--out", str(out), "--tag", f"v{__version__}"]), 0)
            sums = dict(reversed(line.split("  ")) for line in (out / br.SUMS).read_text(encoding="utf-8").splitlines())
            files = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in out.iterdir() if p.name != br.SUMS}
        self.assertEqual(sums, files)
        self.assertIn(f"exposure-window-{__version__}.tar.gz", files)

    @unittest.skipUnless(IS_CHECKOUT, "git archive needs a git checkout")
    def test_an_old_file_in_the_folder_is_left_out_of_the_checksums(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "dist"
            out.mkdir()
            (out / "exposure-window-skill-0.0.1.zip").write_bytes(b"old")
            with contextlib.redirect_stdout(io.StringIO()):
                br.main(["--out", str(out)])
            listed = (out / br.SUMS).read_text(encoding="utf-8")
        self.assertNotIn("0.0.1", listed)

    def test_a_tag_that_does_not_match_the_version_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "dist"
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(br.main(["--out", str(out), "--tag", "v9.9.9"]), 2)
            self.assertFalse(out.exists())


class ReleaseNotesTests(unittest.TestCase):
    CHANGELOG = ("# Changelog\n\n## [0.2.0] - 2027-01-01\n\nLater.\n\n## [0.1.0] - 2026-11-30\n\nFirst.\n\n"
                 "[0.2.0]: https://example.com/releases/v0.2.0\n[0.1.0]: https://example.com/releases/v0.1.0\n")

    def test_notes_are_the_versions_own_section(self):
        self.assertEqual(br.notes_for("0.1.0", self.CHANGELOG), "First.\n")
        self.assertEqual(br.notes_for("0.2.0", self.CHANGELOG), "Later.\n")

    def test_a_missing_version_has_no_notes(self):
        self.assertEqual(br.notes_for("0.3.0", self.CHANGELOG), "")

    def test_this_version_has_notes_in_the_changelog(self):
        changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertTrue(br.notes_for(__version__, changelog).strip())


if __name__ == "__main__":
    unittest.main()
