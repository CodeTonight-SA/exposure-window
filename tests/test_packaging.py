"""The harness packaging: one name and version everywhere, a skill that finds its package, a safe installer."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from helpers import ROOT

from exposure_window import __version__

SKILL = ROOT / "skills" / "exposure-window"
MANIFESTS = (".claude-plugin/plugin.json", ".codex-plugin/plugin.json", "gemini-extension.json")


def frontmatter(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    block = text.split("---", 2)[1]
    return dict(line.split(":", 1) for line in block.strip().splitlines() if ":" in line)


class ManifestTests(unittest.TestCase):
    def test_every_manifest_names_the_same_plugin_and_version(self):
        found = {m: json.loads((ROOT / m).read_text(encoding="utf-8")) for m in MANIFESTS}
        self.assertEqual({(d["name"], d["version"]) for d in found.values()}, {("exposure-window", __version__)})

    def test_marketplaces_point_at_this_repository_root(self):
        claude = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
        codex = json.loads((ROOT / ".agents" / "plugins" / "marketplace.json").read_text(encoding="utf-8"))
        self.assertEqual(claude["plugins"][0]["source"], "./")
        self.assertEqual(codex["plugins"][0]["source"], {"source": "local", "path": "./"})

    def test_skill_frontmatter_matches_its_folder(self):
        meta = frontmatter(SKILL / "SKILL.md")
        self.assertEqual(meta["name"].strip(), SKILL.name)
        self.assertIn("Read-only", meta["description"])

    def test_every_manifest_carries_the_no_endorsement_line(self):
        texts = [(ROOT / m).read_text(encoding="utf-8").lower() for m in MANIFESTS]
        self.assertTrue(all("not reviewed or endorsed by andrew baker or capitec" in t for t in texts))


class SkillLauncherTests(unittest.TestCase):
    def test_launcher_finds_the_package_from_the_repository(self):
        out = subprocess.run([sys.executable, str(SKILL / "scripts" / "run.py"), "--version"],
                             capture_output=True, text=True, check=False, cwd=tempfile.gettempdir())
        self.assertEqual((out.returncode, out.stdout.strip()), (0, f"exposure-window {__version__}"))

    def test_launcher_explains_a_missing_package(self):
        with tempfile.TemporaryDirectory() as tmp:
            lonely = Path(tmp) / "a" / "b" / "scripts"
            lonely.mkdir(parents=True)
            shutil.copy(SKILL / "scripts" / "run.py", lonely / "run.py")
            out = subprocess.run([sys.executable, str(lonely / "run.py"), "--version"],
                                 capture_output=True, text=True, check=False)
        self.assertEqual(out.returncode, 2)
        self.assertIn("pipx install", out.stderr)


class ActionTests(unittest.TestCase):
    def test_inputs_never_reach_the_shell_script_directly(self):
        text = (ROOT / "action.yml").read_text(encoding="utf-8")
        script = text.split("run: |", 1)[1]
        self.assertNotIn("${{ inputs.", script)
        self.assertIn("using: composite", text)

    def test_report_only_is_the_default(self):
        text = (ROOT / "action.yml").read_text(encoding="utf-8")
        self.assertRegex(text, re.compile(r'report-only:\n(?:.*\n)*?\s+default: "true"'))


@unittest.skipIf(os.name == "nt" or not shutil.which("bash"), "install.sh needs bash; install.ps1 serves Windows")
class InstallerTests(unittest.TestCase):
    def run_install(self, home: Path, *args: str) -> str:
        env = dict(os.environ, HOME=str(home))
        out = subprocess.run(["bash", str(ROOT / "install.sh"), *args], capture_output=True, text=True,
                             env=env, check=True)
        return out.stdout

    def test_dry_run_changes_nothing(self):
        with tempfile.TemporaryDirectory() as home:
            out = self.run_install(Path(home), "--only", "generic")
            self.assertIn("would copy", out)
            self.assertFalse((Path(home) / ".agents").exists())

    def test_apply_twice_changes_nothing_the_second_time(self):
        with tempfile.TemporaryDirectory() as home:
            self.run_install(Path(home), "--apply", "--only", "generic")
            second = self.run_install(Path(home), "--apply", "--only", "generic")
            installed = Path(home) / ".agents" / "skills" / "exposure-window"
            self.assertIn("already up to date", second)
            self.assertTrue((installed / "vendor" / "exposure_window" / "__init__.py").is_file())
            self.assertEqual(sorted(p.name for p in installed.parent.iterdir()), ["exposure-window"])

    def test_unknown_option_is_refused(self):
        with tempfile.TemporaryDirectory() as home:
            with self.assertRaises(subprocess.CalledProcessError):
                self.run_install(Path(home), "--frobnicate")


if __name__ == "__main__":
    unittest.main()
