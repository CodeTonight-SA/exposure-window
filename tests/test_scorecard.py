"""The nine monthly measures: never an estimate, and measured values beat self-reported ones."""
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from exposure_window.scorecard import MEASURES, build_scorecard, template

NOW = datetime(2026, 11, 30, tzinfo=timezone.utc)


def statuses(answers, drills=None):
    return {row.measure.number: (row.status, row.source) for row in build_scorecard(answers, drills, NOW)}


class ScorecardTests(unittest.TestCase):
    def test_template_has_every_key_and_no_values(self):
        keys = {k for m in MEASURES for k in m.keys}
        made = template()
        self.assertEqual(set(made) - {"_notes"}, keys)
        self.assertTrue(all(made[k] is None for k in keys))

    def test_no_answers_means_nine_not_measured(self):
        self.assertEqual({s for s, _ in statuses({}).values()}, {"not measured"})

    def test_answers_meet_or_miss_his_targets(self):
        answers = {"time_to_identify_exposure_hours": 6, "time_to_verified_containment_hours": 20,
                   "edr_coverage_percent": 100, "edr_prevention_mode": True, "phishing_resistant_mfa_percent": 40,
                   "lateral_movement_last_tested": "2026-11-01", "lateral_movement_shrinking": True,
                   "critical_systems": 12, "critical_systems_restored_twice_last_year": 3}
        got = statuses(answers)
        expected = {1: "misses", 2: "meets", 5: "meets", 6: "misses", 7: "meets", 9: "misses"}
        self.assertEqual({n: got[n][0] for n in expected}, expected)
        self.assertEqual(got[1][1], "self-reported")

    def test_unknown_answers_stay_unknown(self):
        got = statuses({"time_to_identify_exposure_hours": "don't know", "edr_coverage_percent": 100})
        self.assertEqual((got[1][0], got[5][0]), ("not measured", "not measured"))

    def test_untested_lateral_movement_misses(self):
        self.assertEqual(statuses({"lateral_movement_last_tested": "never"})[7][0], "misses")
        old = (NOW - timedelta(days=200)).date().isoformat()
        self.assertEqual(statuses({"lateral_movement_last_tested": old, "lateral_movement_shrinking": True})[7][0],
                         "misses")

    def test_drill_log_beats_the_answers_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "drills.csv"
            log.write_text("date,kind,system,minutes,result,notes\n2026-11-20,containment,payments,9,pass,\n",
                           encoding="utf-8")
            got = statuses({"seal_off_minutes": 45}, drills=log)
        self.assertEqual(got[8], ("meets", "drill log"))


class DrillScoringTests(unittest.TestCase):
    """The scorecard judges the drill log the same way `check` does."""

    def card(self, rows, answers):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "drills.csv"
            log.write_text("date,kind,system,minutes,result,notes\n" + rows, encoding="utf-8")
            return {r.measure.number: r for r in build_scorecard(answers, log, NOW)}

    def test_a_failed_recent_drill_misses_whatever_the_answers_say(self):
        row = self.card("2026-11-25,containment,payments,9,fail,\n", {"seal_off_minutes": 5})[8]
        self.assertEqual((row.status, row.source, row.value), ("misses", "drill log", "the last drill failed"))

    def test_an_old_drill_is_not_used(self):
        row = self.card("2026-05-01,containment,payments,9,pass,\n", {"seal_off_minutes": 45})[8]
        self.assertEqual((row.status, row.source), ("misses", "self-reported"))


if __name__ == "__main__":
    unittest.main()
