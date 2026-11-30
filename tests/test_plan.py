"""The six-month plan: findings land in the right workstream with an owner and a Done-when test."""
import json
import unittest
from datetime import datetime, timezone

from helpers import drill_log, fixture_repo, now_utc

from exposure_window import __version__
from exposure_window.checks import run_check
from exposure_window.plan import build_plan, month_name, render_plan_json, render_plan_text
from exposure_window.report import render_json, result_from_json

START = datetime(2026, 12, 1, tzinfo=timezone.utc)


class PlanFixture(unittest.TestCase):
    """Builds a plan once from a fresh copy of the insecure fixture."""

    @classmethod
    def setUpClass(cls):
        now = now_utc()
        cls.holder, root = fixture_repo("insecure", now, commit_age_days=120, drills=drill_log(now, 200, 400))
        cls.result = run_check(root, now=now, include_host=False, label="insecure")
        cls.streams = {s.workstream.key: s for s in build_plan(cls.result)}

    @classmethod
    def tearDownClass(cls):
        cls.holder.cleanup()

    def titles(self, key):
        return [a.title for a in self.streams[key].from_scan]


class PlanRoutingTests(PlanFixture):
    def test_findings_land_in_their_controls_workstream(self):
        self.assertTrue(any("Administrative port" in t for t in self.titles("attack-surface")))
        self.assertTrue(any("restore drill" in t for t in self.titles("recovery-time")))
        self.assertTrue(any("drill" in t for t in self.titles("response-time")))

    def test_secret_actions_go_to_identity_and_cloud_leads(self):
        secret = [a for a in self.streams["blast-radius"].from_scan if "Possible" in a.title]
        self.assertEqual({a.owner for a in secret}, {"Identity and cloud leads"})

    def test_repeated_findings_become_one_action(self):
        privileged = [t for t in self.titles("blast-radius") if t.startswith("Container setting")]
        self.assertEqual(len(privileged), 1)
        self.assertIn("and 1 more like it", privileged[0])


class PlanOutputTests(PlanFixture):
    def test_every_workstream_lists_what_the_scan_cannot_see(self):
        self.assertTrue(all(s.to_confirm for s in self.streams.values()))

    def test_months_roll_over_the_year(self):
        self.assertEqual((month_name(START, 0), month_name(START, 1)), ("December 2026", "January 2027"))

    def test_plan_from_saved_check_json_matches_a_direct_plan(self):
        saved = result_from_json(json.loads(render_json(self.result, __version__)))
        direct = json.loads(render_plan_json(build_plan(self.result), self.result, START, __version__))
        again = json.loads(render_plan_json(build_plan(saved), saved, START, __version__))
        self.assertEqual(again["workstreams"], direct["workstreams"])
        self.assertIn("Workstream 4", render_plan_text(build_plan(saved), saved, START, __version__))


class SavedCheckTests(unittest.TestCase):
    def test_unknown_finding_ids_are_refused(self):
        payload = {"generated_at": "2026-11-30T00:00:00Z",
                   "findings": [{"id": "made.up", "status": "fail", "title": "x"}]}
        with self.assertRaises(ValueError):
            result_from_json(payload)


if __name__ == "__main__":
    unittest.main()
