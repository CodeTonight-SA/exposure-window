"""The command line: exit codes, formats and usage errors."""
import contextlib
import io
import json
import tempfile
import unittest

from helpers import drill_log, fixture_repo, now_utc

from exposure_window import __version__
from exposure_window.cli import main


def run(argv):
    """(exit code, stdout, stderr) for one command, with argparse's SystemExit turned into an exit code."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main(argv)
        except SystemExit as exc:
            code = exc.code
    return code, out.getvalue(), err.getvalue()


class ExitCodeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        now = now_utc()
        cls.insecure_holder, cls.insecure = fixture_repo("insecure", now, commit_age_days=120,
                                                         drills=drill_log(now, 200, 400))
        cls.clean_holder, cls.clean = fixture_repo("clean", now, commit_age_days=5, drills=drill_log(now, 10, 30))

    @classmethod
    def tearDownClass(cls):
        cls.insecure_holder.cleanup()
        cls.clean_holder.cleanup()

    def test_findings_exit_1(self):
        self.assertEqual(run(["check", str(self.insecure), "--no-host"])[0], 1)

    def test_clean_exits_0(self):
        self.assertEqual(run(["check", str(self.clean), "--no-host"])[0], 0)

    def test_report_only_exits_0_even_with_findings(self):
        self.assertEqual(run(["check", str(self.insecure), "--no-host", "--report-only"])[0], 0)

    def test_json_output_parses_and_counts_match(self):
        code, out, _ = run(["check", str(self.insecure), "--no-host", "--format", "json"])
        payload = json.loads(out)
        self.assertEqual((code, payload["tool"], payload["needs_action"]), (1, "exposure-window", True))
        self.assertEqual(payload["summary"]["fail"], sum(f["status"] == "fail" for f in payload["findings"]))

    def test_markdown_output_has_a_section_per_control(self):
        _, out, _ = run(["check", str(self.clean), "--no-host", "--format", "markdown"])
        self.assertEqual(sum(line.startswith("## ") for line in out.splitlines()), 6)


class UsageErrorTests(unittest.TestCase):
    def test_missing_folder_exits_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, _, err = run(["check", f"{tmp}/does-not-exist", "--no-host"])
        self.assertEqual(code, 2)
        self.assertIn("is not a folder", err)

    def test_unknown_option_exits_2(self):
        self.assertEqual(run(["check", "--no-such-option"])[0], 2)

    def test_no_command_exits_2(self):
        self.assertEqual(run([])[0], 2)

    def test_version(self):
        code, out, _ = run(["--version"])
        self.assertEqual((code, out.strip()), (0, f"exposure-window {__version__}"))


if __name__ == "__main__":
    unittest.main()
