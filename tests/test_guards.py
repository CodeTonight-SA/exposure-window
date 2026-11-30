"""Guards on the code itself: guidance for every finding, no network outside two modules, one version."""
import ast
import re
import unittest
from pathlib import Path

from helpers import ROOT

from exposure_window import __version__
from exposure_window.controls import CONTROL_BY_KEY, GUIDANCE

PACKAGE = ROOT / "exposure_window"
NETWORK_MODULES = frozenset({"socket", "ssl", "http", "urllib", "ftplib", "smtplib", "telnetlib", "xmlrpc",
                             "asyncio", "requests", "httpx", "aiohttp", "urllib3"})
# Only `edge` may open network connections, and only the GitHub alert source may run the GitHub CLI.
NETWORK_ALLOWED = frozenset({"edge.py"})
GH_ALLOWED = frozenset({"github_source.py"})
FINDING_ID_RE = re.compile(r'Finding\(\s*"([a-z]+\.[a-z0-9-]+)"')


def modules():
    return sorted(PACKAGE.rglob("*.py"))


def imported(path: Path) -> set:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names = [alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names]
    names += [node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module and node.level == 0]
    return {name.split(".")[0] for name in names}


def runs_gh(path: Path) -> bool:
    """True when the module builds a command list whose first element is "gh"."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    lists = [n for n in ast.walk(tree) if isinstance(n, (ast.List, ast.Tuple)) and n.elts]
    return any(isinstance(n.elts[0], ast.Constant) and n.elts[0].value == "gh" for n in lists)


class GuidanceTests(unittest.TestCase):
    def emitted_ids(self):
        return {m.group(1) for path in modules() for m in FINDING_ID_RE.finditer(path.read_text(encoding="utf-8"))}

    def test_every_emitted_finding_has_guidance(self):
        self.assertEqual(self.emitted_ids() - set(GUIDANCE), set())

    def test_no_guidance_without_a_finding(self):
        self.assertEqual(set(GUIDANCE) - self.emitted_ids(), set())

    def test_guidance_names_a_known_control_and_has_text(self):
        bad = [fid for fid, g in GUIDANCE.items()
               if g.control not in CONTROL_BY_KEY or not (g.why and g.done_when and g.next_step)]
        self.assertEqual(bad, [])


class NetworkIsolationTests(unittest.TestCase):
    """The scope is the exposure_window package. Maintainer scripts under scripts/ are outside it."""

    def test_only_edge_imports_network_modules(self):
        offenders = [p.name for p in modules() if imported(p) & NETWORK_MODULES and p.name not in NETWORK_ALLOWED]
        self.assertEqual(offenders, [])

    def test_only_the_github_source_runs_the_github_cli(self):
        offenders = [p.name for p in modules() if runs_gh(p) and p.name not in GH_ALLOWED]
        self.assertEqual(offenders, [])

    def test_the_detector_sees_a_network_import(self):
        """The guard must be able to fail: a module importing socket is detected."""
        probe = ROOT / "tests" / "fixtures" / "network_probe.py.txt"
        self.assertIn("socket", imported(probe))


class VersionTests(unittest.TestCase):
    def test_pyproject_and_package_agree(self):
        text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertEqual(re.search(r'^version\s*=\s*"([^"]+)"', text, re.M).group(1), __version__)


if __name__ == "__main__":
    unittest.main()
