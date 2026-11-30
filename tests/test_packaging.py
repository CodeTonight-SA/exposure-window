"""The harness packaging: one name and version everywhere, a skill that finds its package, safe installers."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

from helpers import FIXTURES, ROOT

from exposure_window import __version__

SKILL = ROOT / "skills" / "exposure-window"
MANIFESTS = (".claude-plugin/plugin.json", ".codex-plugin/plugin.json", "gemini-extension.json")
NO_ENDORSEMENT = "not reviewed or endorsed by andrew baker or capitec"
HAS_BASH = os.name != "nt" and shutil.which("bash") is not None
PWSH = shutil.which("pwsh")
# GitHub's hosted runners all have PowerShell 7, so there a missing pwsh is a failure, not a skip.
IN_GITHUB_ACTIONS = os.environ.get("GITHUB_ACTIONS") == "true"
ACTION_REF_RE = re.compile(r"CodeTonight-SA/exposure-window@(v[0-9][^\s`]*)")
# A stand-in for the codex command: it logs each call and lists the plugin with the status in $STUB_STATUS.
STUB_CODEX = """#!/bin/sh
echo "$*" >> "$STUB_LOG"
case "$*" in
  "plugin add"*) exit "${STUB_ADD_EXIT:-0}" ;;
  "plugin list") printf 'PLUGIN  STATUS  VERSION  SOURCE\\nexposure-window@exposure-window  %s  0.1.0  ./\\n' "$STUB_STATUS" ;;
  "plugin marketplace list") printf 'MARKETPLACE  ROOT\\nexposure-window  ./\\n' ;;
esac
"""


def frontmatter(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    block = text.split("---", 2)[1]
    return dict(line.split(":", 1) for line in block.strip().splitlines() if ":" in line)


def load_json(relative: str) -> dict:
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


def action_script() -> str:
    """The run: block of action.yml, dedented, read without a YAML library."""
    lines = (ROOT / "action.yml").read_text(encoding="utf-8").splitlines()
    starts = [i for i, line in enumerate(lines) if line.strip() == "run: |"]
    if len(starts) != 1:
        raise AssertionError(f"action.yml has {len(starts)} 'run: |' blocks; this helper reads exactly one")
    start = starts[0]
    indent = len(lines[start]) - len(lines[start].lstrip())
    body = []
    for line in lines[start + 1:]:
        if line.strip() and len(line) - len(line.lstrip()) <= indent:
            break
        body.append(line)
    return textwrap.dedent("\n".join(body)) + "\n"


class ManifestTests(unittest.TestCase):
    def test_every_manifest_names_the_same_plugin_and_version(self):
        found = [load_json(m) for m in MANIFESTS]
        self.assertEqual({(d["name"], d["version"]) for d in found}, {("exposure-window", __version__)})

    def test_marketplaces_list_this_plugin_from_this_repository(self):
        claude = load_json(".claude-plugin/marketplace.json")
        codex = load_json(".agents/plugins/marketplace.json")
        names = {claude["name"], codex["name"], claude["plugins"][0]["name"], codex["plugins"][0]["name"]}
        self.assertEqual(names, {"exposure-window"})
        self.assertEqual(claude["plugins"][0]["source"], "./")
        self.assertEqual(codex["plugins"][0]["source"], {"source": "local", "path": "./"})

    def test_skill_frontmatter_matches_its_folder(self):
        meta = frontmatter(SKILL / "SKILL.md")
        self.assertEqual(meta["name"].strip(), SKILL.name)
        self.assertIn("Read-only", meta["description"])

    def test_every_pinned_action_reference_names_this_version(self):
        docs = [ROOT / "README.md", *sorted((ROOT / "docs").rglob("*.md"))]
        refs = {ref for doc in docs for ref in ACTION_REF_RE.findall(doc.read_text(encoding="utf-8"))}
        self.assertEqual(refs, {f"v{__version__}"})

    def test_every_description_carries_the_no_endorsement_line(self):
        texts = [(ROOT / m).read_text(encoding="utf-8").lower() for m in MANIFESTS]
        texts.append(load_json(".claude-plugin/marketplace.json")["description"].lower())
        self.assertTrue(all(NO_ENDORSEMENT in t for t in texts))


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


class ActionManifestTests(unittest.TestCase):
    def test_inputs_never_reach_the_shell_script_directly(self):
        self.assertNotIn("${{ inputs.", action_script())
        self.assertIn("using: composite", (ROOT / "action.yml").read_text(encoding="utf-8"))

    def test_report_only_is_the_default(self):
        text = (ROOT / "action.yml").read_text(encoding="utf-8")
        self.assertRegex(text, re.compile(r'report-only:\n(?:.*\n)*?\s+default: "true"'))


@unittest.skipUnless(HAS_BASH, "the action's script runs under bash")
class ActionScriptTests(unittest.TestCase):
    """The action's script, run the way GitHub runs a composite bash step: bash -eo pipefail."""

    def _run(self, target: Path, report_only: str, sarif: str = "out.sarif", run: str = "",
             flags: tuple = ("-eo", "pipefail")):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        tmp = Path(holder.name)
        (tmp / "a-file").write_text("", encoding="utf-8")
        if run:
            (tmp / "fake_run.py").write_text(run, encoding="utf-8")
        env = dict(os.environ, EW_PATH=str(target), EW_REPORT_ONLY=report_only, EW_SARIF=str(tmp / sarif),
                   EW_RUN=str(tmp / "fake_run.py") if run else str(SKILL / "scripts" / "run.py"),
                   GITHUB_OUTPUT=str(tmp / "output"),
                   GITHUB_STEP_SUMMARY=str(tmp / "summary.md"))
        out = subprocess.run(["bash", "--noprofile", "--norc", *flags, "-c", action_script()],
                             env=env, capture_output=True, text=True, check=False)
        return out.returncode, tmp

    def test_report_only_writes_both_reports_and_passes(self):
        rc, tmp = self._run(FIXTURES / "insecure", "true")
        sarif = json.loads((tmp / "out.sarif").read_text(encoding="utf-8"))
        self.assertEqual(rc, 0)
        self.assertTrue(sarif["runs"][0]["results"])
        self.assertIn("sarif-file=", (tmp / "output").read_text(encoding="utf-8"))
        self.assertIn("exposure-window", (tmp / "summary.md").read_text(encoding="utf-8"))

    def test_enforcing_fails_on_findings(self):
        rc, _ = self._run(FIXTURES / "insecure", "false")
        self.assertEqual(rc, 1)

    def test_a_report_only_value_other_than_true_or_false_is_refused(self):
        rc, tmp = self._run(FIXTURES / "insecure", "yes")
        self.assertEqual(rc, 2)
        self.assertFalse((tmp / "out.sarif").exists())

    def test_a_missing_folder_fails_even_in_report_only_mode_and_names_no_report(self):
        rc, tmp = self._run(ROOT / "no-such-folder", "true")
        self.assertEqual(rc, 2)
        self.assertFalse((tmp / "output").exists())

    def test_the_report_folder_is_created(self):
        rc, tmp = self._run(FIXTURES / "insecure", "true", sarif="reports/ci/out.sarif")
        self.assertEqual(rc, 0)
        self.assertTrue(json.loads((tmp / "reports" / "ci" / "out.sarif").read_text(encoding="utf-8"))["runs"])

    def test_a_report_path_that_cannot_be_written_fails_and_names_no_report(self):
        rc, tmp = self._run(FIXTURES / "insecure", "true", sarif="a-file/out.sarif")
        self.assertEqual(rc, 2)
        self.assertFalse((tmp / "output").exists())

    def test_a_check_that_crashes_mid_report_names_no_report_even_without_pipefail(self):
        crash = 'import sys\nprint("{\\"runs\\": [")\nsys.exit(1)\n'
        rc, tmp = self._run(FIXTURES / "insecure", "true", run=crash, flags=("-e",))
        self.assertEqual(rc, 2)
        self.assertFalse((tmp / "output").exists())
        self.assertFalse((tmp / "out.sarif").exists())


class _InstallerContract:
    """What both installers must do. Each subclass says how to run its installer."""

    APPLY = ""

    def _only(self, value: str) -> list:
        raise NotImplementedError

    def _invoke(self, home: Path, args: list, env=None) -> subprocess.CompletedProcess:
        raise NotImplementedError

    def _run_ok(self, home: Path, *args: str, env=None) -> str:
        out = self._invoke(home, list(args), env)
        self.assertEqual(out.returncode, 0, out.stderr)
        return out.stdout

    def _stub_codex(self, folder: Path) -> dict:
        """Put a stand-in codex first on PATH; returns the environment that uses it."""
        stub = folder / "bin" / "codex"
        stub.parent.mkdir()
        stub.write_text(STUB_CODEX, encoding="utf-8")
        stub.chmod(0o755)
        return {"PATH": f"{stub.parent}{os.pathsep}{os.environ['PATH']}", "STUB_LOG": str(folder / "calls.log")}

    def test_dry_run_changes_nothing(self):
        with tempfile.TemporaryDirectory() as home:
            out = self._run_ok(Path(home), *self._only("generic"))
            self.assertIn("would copy", out)
            self.assertFalse((Path(home) / ".agents").exists())

    def test_apply_twice_changes_nothing_the_second_time(self):
        with tempfile.TemporaryDirectory() as home:
            self._run_ok(Path(home), self.APPLY, *self._only("generic"))
            second = self._run_ok(Path(home), self.APPLY, *self._only("generic"))
            installed = Path(home) / ".agents" / "skills" / "exposure-window"
            version = subprocess.run([sys.executable, str(installed / "scripts" / "run.py"), "--version"],
                                     capture_output=True, text=True, check=False)
            self.assertIn("already up to date", second)
            self.assertEqual(version.stdout.strip(), f"exposure-window {__version__}")

    def test_a_changed_copy_is_backed_up_outside_the_skill_folder(self):
        with tempfile.TemporaryDirectory() as home:
            skills = Path(home) / ".agents" / "skills"
            self._run_ok(Path(home), self.APPLY, *self._only("generic"))
            (skills / "exposure-window" / "SKILL.md").write_text("an older copy\n", encoding="utf-8")
            out = self._run_ok(Path(home), self.APPLY, *self._only("generic"))
            kept = sorted((Path(home) / ".exposure-window" / "backups").glob("generic-*/exposure-window/SKILL.md"))
            self.assertIn("kept the previous copy", out)
            self.assertEqual([p.read_text(encoding="utf-8") for p in kept], ["an older copy\n"])
            self.assertEqual(sorted(p.name for p in skills.iterdir()), ["exposure-window"])

    def test_an_unknown_target_is_a_usage_error(self):
        with tempfile.TemporaryDirectory() as home:
            out = self._invoke(Path(home), [self.APPLY, *self._only("generic,frobnicate")])
            self.assertEqual(out.returncode, 2)
            self.assertFalse((Path(home) / ".agents").exists())

    @unittest.skipIf(os.name == "nt", "the stand-in codex is a shell script")
    def test_codex_is_left_alone_when_installed_and_added_when_not(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = self._stub_codex(Path(tmp))
            kept = self._run_ok(Path(tmp), self.APPLY, *self._only("codex"), env=dict(env, STUB_STATUS="installed, enabled"))
            added = self._run_ok(Path(tmp), *self._only("codex"), env=dict(env, STUB_STATUS="not installed"))
            calls = (Path(tmp) / "calls.log").read_text(encoding="utf-8")
        self.assertIn("already installed", kept)
        self.assertIn("would run: codex plugin add exposure-window@exposure-window", added)
        self.assertNotIn("plugin add", calls)

    @unittest.skipIf(os.name == "nt", "the stand-in codex is a shell script")
    def test_a_failed_install_step_fails_the_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(self._stub_codex(Path(tmp)), STUB_STATUS="not installed", STUB_ADD_EXIT="3")
            out = self._invoke(Path(tmp), [self.APPLY, *self._only("codex")], env)
        self.assertNotEqual(out.returncode, 0)

    def test_an_empty_target_list_is_refused(self):
        with tempfile.TemporaryDirectory() as home:
            out = self._invoke(Path(home), [self.APPLY, *self._only("")])
            self.assertNotEqual(out.returncode, 0)
            self.assertFalse((Path(home) / ".agents").exists())


class _InstallerTargetsContract:
    """Targets beyond the generic folder, which both installers must handle alike."""

    def test_several_targets_install_in_one_run(self):
        with tempfile.TemporaryDirectory() as home:
            (Path(home) / ".config" / "opencode").mkdir(parents=True)
            out = self._run_ok(Path(home), self.APPLY, *self._only("generic,opencode"))
            installed = [Path(home) / f / "exposure-window" / "SKILL.md" for f in (".agents/skills", ".config/opencode/skills")]
            self.assertEqual([p.is_file() for p in installed], [True, True])
            self.assertEqual(out.count("copied the skill"), 2)


@unittest.skipUnless(HAS_BASH, "install.sh needs bash; install.ps1 serves Windows")
class ShellInstallerTests(_InstallerContract, _InstallerTargetsContract, unittest.TestCase):
    APPLY = "--apply"

    def _only(self, value: str) -> list:
        return ["--only", value]

    def _invoke(self, home: Path, args: list, env=None) -> subprocess.CompletedProcess:
        return subprocess.run(["bash", str(ROOT / "install.sh"), *args], capture_output=True, text=True,
                              env=dict(os.environ, HOME=str(home), **(env or {})), check=False)

    def test_help_is_the_header_comment_only(self):
        with tempfile.TemporaryDirectory() as home:
            out = self._run_ok(Path(home), "--help")
        self.assertIn("dry run by default", out)
        self.assertNotIn("set -euo", out)

    def test_only_with_no_value_is_a_usage_error(self):
        with tempfile.TemporaryDirectory() as home:
            self.assertEqual(self._invoke(Path(home), ["--only"]).returncode, 2)

    def test_only_equals_form_is_accepted(self):
        with tempfile.TemporaryDirectory() as home:
            self.assertIn("would copy", self._run_ok(Path(home), "--only=generic"))

    def test_unknown_option_is_a_usage_error(self):
        with tempfile.TemporaryDirectory() as home:
            self.assertEqual(self._invoke(Path(home), ["--frobnicate"]).returncode, 2)


@unittest.skipUnless(PWSH or IN_GITHUB_ACTIONS, "PowerShell 7 (pwsh) is not installed")
class PowerShellInstallerTests(_InstallerContract, _InstallerTargetsContract, unittest.TestCase):
    APPLY = "-Apply"

    @classmethod
    def setUpClass(cls):
        if PWSH is None:
            raise AssertionError("pwsh is missing on this GitHub runner, so the Windows installer went untested")

    def _only(self, value: str) -> list:
        return ["-Only", value]

    def _invoke(self, home: Path, args: list, env=None) -> subprocess.CompletedProcess:
        command = [PWSH, "-NoLogo", "-NoProfile", "-NonInteractive", "-File", str(ROOT / "install.ps1"),
                   "-HomeDir", str(home), *args]
        return subprocess.run(command, capture_output=True, text=True, env=dict(os.environ, **(env or {})), check=False)


if __name__ == "__main__":
    unittest.main()
