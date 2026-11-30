"""End-to-end checks on the two fixtures: every planted finding is found, the clean one finds nothing to act on."""
import unittest
from collections import Counter

from helpers import HAS_GIT, PLANTED_SECRETS, drill_log, fixture_repo, now_utc

from exposure_window import __version__
from exposure_window.checks import run_check
from exposure_window.files import load_repo
from exposure_window.model import ACTION_STATUSES, CHECK, FAIL
from exposure_window.report import RENDERERS

EXPECTED_INSECURE = Counter({
    ("edge.public-ingress-no-edge", CHECK): 1,
    ("egress.open-egress", CHECK): 1,
    ("egress.k8s-no-default-deny", CHECK): 1,
    ("patch.update-bot-slow", CHECK): 1,
    ("patch.image-unpinned", CHECK): 2,
    ("blast.secret-in-code", FAIL): 3,
    ("edge.admin-port-open", FAIL): 1,
    ("blast.imdsv1-allowed", FAIL): 1,
    ("blast.wildcard-action", FAIL): 1,
    ("blast.privileged-container", FAIL): 2,
    ("blast.imds-unset", CHECK): 1,
    ("blast.long-lived-key", CHECK): 1,
    ("response.runbook-no-undo", CHECK): 1,
    ("response.no-detection-in-code", CHECK): 1,
    ("response.drill-stale", CHECK): 1,
    ("recovery.restore-drill-stale", FAIL): 1,
    ("recovery.backups-mutable", CHECK): 1,
})


class InsecureFixture(unittest.TestCase):
    """Runs the check once on a fresh copy of the insecure fixture, committed 120 days ago."""

    @classmethod
    def setUpClass(cls):
        cls.now = now_utc()
        cls.holder, cls.root = fixture_repo("insecure", cls.now, commit_age_days=120,
                                            drills=drill_log(cls.now, 200, 400))
        cls.result = run_check(cls.root, now=cls.now, include_host=False, label="insecure")

    @classmethod
    def tearDownClass(cls):
        cls.holder.cleanup()

    def found(self):
        return Counter((f.id, f.status) for f in self.result.findings if f.status in ACTION_STATUSES)


class InsecureFindingTests(InsecureFixture):
    def test_every_planted_finding_is_found(self):
        missing = EXPECTED_INSECURE - self.found()
        self.assertEqual(missing, Counter(), f"not found: {dict(missing)}")

    def test_nothing_unexpected_is_reported(self):
        extra = self.found() - EXPECTED_INSECURE - Counter({("patch.lockfile-stale", CHECK): 1})
        self.assertEqual(extra, Counter(), f"unexpected: {dict(extra)}")

    @unittest.skipUnless(HAS_GIT, "git is not installed")
    def test_stale_lockfile_is_found_from_git_history(self):
        stale = [f for f in self.result.findings if f.id == "patch.lockfile-stale"]
        self.assertEqual([f.where for f in stale], ["package-lock.json"])
        self.assertIn("120 days", stale[0].title)

    def test_findings_point_at_the_right_lines(self):
        places = {(f.id, f.where) for f in self.result.findings}
        self.assertIn(("edge.admin-port-open", "infra/main.tf:21"), places)
        self.assertIn(("blast.imdsv1-allowed", "infra/main.tf:32"), places)
        self.assertIn(("blast.secret-in-code", "web/public/app.js:2"), places)


class InsecureOutputTests(InsecureFixture):
    def test_no_output_format_contains_a_planted_secret(self):
        outputs = {name: render(self.result, __version__) for name, render in RENDERERS.items()}
        leaks = [(name, secret) for name, text in outputs.items() for secret in PLANTED_SECRETS if secret in text]
        self.assertEqual(leaks, [])

    def test_secret_findings_carry_a_digest_not_the_value(self):
        secrets = [f for f in self.result.findings if f.id == "blast.secret-in-code"]
        self.assertTrue(all(f.evidence.startswith("sha256:") and len(f.evidence) == 19 for f in secrets))

    def test_front_end_password_fails_and_names_the_bundle(self):
        bundle = [f for f in self.result.findings if f.where == "web/public/app.js:2"]
        self.assertEqual([(f.status, f.title) for f in bundle],
                         [(FAIL, "Possible hard-coded credential in a front-end bundle")])


class CleanFixtureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.now = now_utc()
        cls.holder, cls.root = fixture_repo("clean", cls.now, commit_age_days=5, drills=drill_log(cls.now, 10, 30))
        cls.result = run_check(cls.root, now=cls.now, include_host=False, label="clean")

    @classmethod
    def tearDownClass(cls):
        cls.holder.cleanup()

    def test_clean_fixture_needs_no_action(self):
        actions = [(f.id, f.where) for f in self.result.findings if f.status in ACTION_STATUSES]
        self.assertEqual(actions, [])
        self.assertFalse(self.result.needs_action())

    def test_clean_fixture_reports_what_it_found(self):
        passes = {f.id for f in self.result.findings if f.status == "pass"}
        self.assertTrue({"patch.update-bot-daily", "egress.k8s-default-deny", "recovery.backups-immutable",
                         "response.detection-in-code", "response.runbook-with-undo"} <= passes)

    def test_edge_in_code_is_not_measured_rather_than_passed(self):
        edge = [f for f in self.result.findings if f.id.startswith("edge.")]
        self.assertEqual([(f.id, f.status) for f in edge], [("edge.edge-in-code", "not_measured")])


class NoDrillLogTests(unittest.TestCase):
    def test_missing_drill_log_is_not_measured_never_pass_or_fail(self):
        now = now_utc()
        holder, root = fixture_repo("clean", now)
        try:
            result = run_check(root, now=now, include_host=False)
        finally:
            holder.cleanup()
        drills = {f.id: f.status for f in result.findings if "drill" in f.id or "restore" in f.id}
        self.assertEqual(drills, {"response.drill-not-recorded": "not_measured",
                                  "recovery.restore-not-recorded": "not_measured"})


def to_endings(root, ending: bytes):
    """Rewrite every file under root with the given line ending (CRLF for Windows, CR for old Macs)."""
    for path in (p for p in root.rglob("*") if p.is_file()):
        path.write_bytes(path.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", ending))


def to_crlf(root):
    to_endings(root, b"\r\n")


class WindowsLineEndingTests(unittest.TestCase):
    """A repository checked out on Windows has CRLF line endings; the check must read it the same way."""

    def test_text_has_no_carriage_returns_and_keeps_its_line_count(self):
        holder, root = fixture_repo("insecure", now_utc())
        self.addCleanup(holder.cleanup)
        lf_lines = load_repo(root).text("infra/main.tf").count("\n")
        to_crlf(root)
        text = load_repo(root).text("infra/main.tf")
        self.assertNotIn("\r", text)
        self.assertEqual(text.count("\n"), lf_lines)

    def test_old_mac_line_endings_read_as_newlines_too(self):
        holder, root = fixture_repo("insecure", now_utc())
        self.addCleanup(holder.cleanup)
        lf_lines = load_repo(root).text("infra/main.tf").count("\n")
        to_endings(root, b"\r")
        text = load_repo(root).text("infra/main.tf")
        self.assertNotIn("\r", text)
        self.assertEqual(text.count("\n"), lf_lines)

    def test_a_crlf_copy_reports_the_same_findings(self):
        now = now_utc()
        reports = []
        for convert in (False, True):
            holder, root = fixture_repo("insecure", now)
            self.addCleanup(holder.cleanup)
            if convert:
                to_crlf(root)
            result = run_check(root, now=now, include_host=False, label="insecure")
            reports.append(sorted((f.id, f.status, f.where, f.title, f.evidence) for f in result.findings))
        self.assertEqual(reports[0], reports[1])


if __name__ == "__main__":
    unittest.main()
