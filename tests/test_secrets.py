"""Secret detection on a real private key generated for the test. The repository itself holds no key."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from helpers import now_utc

from exposure_window import __version__
from exposure_window.checks.secrets import check_secrets
from exposure_window.files import load_repo
from exposure_window.model import FAIL, CheckResult
from exposure_window.report import RENDERERS

SSH_KEYGEN = shutil.which("ssh-keygen")


@unittest.skipUnless(SSH_KEYGEN, "ssh-keygen is not installed")
class GeneratedKeyTests(unittest.TestCase):
    """A throwaway key is created in a temporary folder, scanned, and deleted with the folder."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = Path(cls.tmp.name)
        made = subprocess.run([SSH_KEYGEN, "-q", "-t", "ed25519", "-N", "", "-C", "exposure-window-test",
                               "-f", str(root / "deploy.key")], capture_output=True, check=False)
        if made.returncode != 0:
            cls.tmp.cleanup()
            raise unittest.SkipTest("ssh-keygen could not create a key here")
        cls.key_line = (root / "deploy.key").read_text(encoding="utf-8").splitlines()[1]
        cls.findings = check_secrets(load_repo(root))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_generated_private_key_is_found_once(self):
        self.assertEqual([(f.where, f.status, f.title) for f in self.findings],
                         [("deploy.key:1", FAIL, "Possible private key in code")])

    def test_key_material_never_reaches_a_report(self):
        result = CheckResult(target="generated", generated_at=now_utc(), findings=self.findings)
        outputs = [render(result, __version__) for render in RENDERERS.values()]
        self.assertFalse(any(self.key_line in text for text in outputs))


if __name__ == "__main__":
    unittest.main()
