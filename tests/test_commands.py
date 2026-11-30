"""The drill, scorecard, window and plan commands end to end, and SARIF output."""
import json
import os
import tempfile
import unittest
from pathlib import Path

from helpers import PLANTED_SECRETS, drill_log, fixture_repo, now_utc
from test_cli import run

from exposure_window import __version__
from exposure_window.checks import run_check
from exposure_window.model import CheckResult, Finding
from exposure_window.report import render_sarif, sarif_location


class InFolder(unittest.TestCase):
    """Runs each test in a fresh temporary folder, so the default drill log lands there."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.old = os.getcwd()
        os.chdir(self.tmp.name)
        self.addCleanup(os.chdir, self.old)


class DrillCommandTests(InFolder):
    def test_add_writes_a_header_once_and_appends(self):
        run(["drill", "add", "--kind", "containment", "--system", "payments", "--minutes", "12"])
        run(["drill", "add", "--kind", "restore", "--system", "db", "--date", "2026-06-01", "--result", "fail"])
        rows = Path("exposure-window-drills.csv").read_text(encoding="utf-8").splitlines()
        self.assertEqual(rows[0], "date,kind,system,minutes,result,notes")
        self.assertEqual(len(rows), 3)
        self.assertTrue(rows[2].startswith("2026-06-01T00:00+00:00,restore,db,,fail"))

    def test_list_shows_drills_and_their_checks(self):
        run(["drill", "add", "--kind", "containment", "--system", "payments", "--minutes", "40"])
        code, out, _ = run(["drill", "list"])
        self.assertEqual(code, 0)
        self.assertIn("payments", out)
        self.assertIn("took 40 minutes", out)

    def test_bad_input_is_a_usage_error(self):
        self.assertEqual(run(["drill", "add", "--kind", "party", "--system", "x"])[0], 2)
        self.assertEqual(run(["drill", "add", "--kind", "restore", "--system", "x", "--date", "soon"])[0], 2)
        self.assertFalse(Path("exposure-window-drills.csv").exists())


class ReportCommandTests(InFolder):
    def test_scorecard_template_is_valid_json(self):
        code, out, _ = run(["scorecard", "--template"])
        self.assertEqual((code, json.loads(out)["seal_off_minutes"]), (0, None))

    def test_window_from_a_file_and_a_missing_file(self):
        Path("log.csv").write_text("id,kind,exploitable_at,neutralised_at\na,x,2026-11-01,2026-11-02\n", encoding="utf-8")
        code, out, _ = run(["window", "log.csv", "--format", "json"])
        self.assertEqual((code, json.loads(out)["overall"]["max_hours"]), (0, 24.0))
        self.assertEqual(run(["window", "missing.csv"])[0], 2)

    def test_window_needs_a_file_or_a_repository(self):
        self.assertEqual(run(["window"])[0], 2)

    def test_plan_start_must_be_a_month(self):
        self.assertEqual(run(["plan", ".", "--no-host", "--start", "next spring"])[0], 2)


class SarifTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        now = now_utc()
        cls.holder, root = fixture_repo("insecure", now, commit_age_days=120, drills=drill_log(now, 200, 400))
        result = run_check(root, now=now, include_host=False)
        result.findings.append(Finding("response.host-no-edr", "check", "No known EDR agent", "this machine"))
        cls.text = render_sarif(result, __version__)
        cls.sarif = json.loads(cls.text)

    @classmethod
    def tearDownClass(cls):
        cls.holder.cleanup()

    def test_structure_and_levels(self):
        run_ = self.sarif["runs"][0]
        self.assertEqual(self.sarif["version"], "2.1.0")
        self.assertEqual({r["level"] for r in run_["results"]}, {"error", "warning"})
        self.assertEqual({r["id"] for r in run_["tool"]["driver"]["rules"]}, {r["ruleId"] for r in run_["results"]})

    def test_findings_without_a_file_are_counted_not_placed(self):
        self.assertEqual(self.sarif["runs"][0]["properties"]["findingsWithoutAFile"], 1)

    def test_no_planted_secret_reaches_sarif(self):
        self.assertEqual([s for s in PLANTED_SECRETS if s in self.text], [])

    def test_locations(self):
        self.assertEqual(sarif_location("infra/main.tf:21")["physicalLocation"],
                         {"artifactLocation": {"uri": "infra/main.tf"}, "region": {"startLine": 21}})
        self.assertNotIn("region", sarif_location("package-lock.json")["physicalLocation"])
        self.assertIsNone(sarif_location("this machine"))

    def test_empty_result_is_valid(self):
        empty = json.loads(render_sarif(CheckResult("x", now_utc()), __version__))
        self.assertEqual(empty["runs"][0]["results"], [])


class SarifFingerprintTests(unittest.TestCase):
    def fingerprint(self, title):
        finding = Finding("response.drill-stale", "check", title, "exposure-window-drills.csv")
        sarif = json.loads(render_sarif(CheckResult("x", now_utc(), [finding]), __version__))
        return sarif["runs"][0]["results"][0]["partialFingerprints"]["exposureWindow/v1"]

    def test_fingerprint_survives_a_title_that_changes_every_day(self):
        self.assertEqual(self.fingerprint("Last containment drill was 200 days ago"),
                         self.fingerprint("Last containment drill was 201 days ago"))


if __name__ == "__main__":
    unittest.main()
