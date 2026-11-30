"""The exposure-window arithmetic, following the numbered rules in docs/measures.md."""
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from exposure_window.window import (Exposure, WindowInputError, build_report, load_exposures, nearest_rank,
                                    render_window_text, stats)

NOW = datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc)


def at(day, hour=0):
    return datetime(2026, 11, day, hour, tzinfo=timezone.utc)


class ArithmeticTests(unittest.TestCase):
    def test_nearest_rank_matches_the_worked_examples(self):
        self.assertEqual(nearest_rank([float(i) for i in range(1, 21)], 0.95), 19.0)
        self.assertEqual(nearest_rank([float(i) for i in range(1, 11)], 0.95), 10.0)
        self.assertEqual(nearest_rank([7.0], 0.95), 7.0)

    def test_nearest_rank_rounds_up_not_to_nearest(self):
        """With 12 values, 0.95 x 12 = 11.4: the rule takes the 12th, where rounding would take the 11th."""
        self.assertEqual(nearest_rank([float(i) for i in range(1, 13)], 0.95), 12.0)

    def test_median_of_an_even_count_is_the_mean_of_the_middle_two(self):
        exposures = [Exposure(str(h), "x", at(1), at(1, h)) for h in (1, 2, 3, 4)]
        self.assertEqual(stats(exposures, NOW).median_hours, 2.5)

    def test_open_exposure_counts_at_its_current_age_as_a_lower_bound(self):
        s = stats([Exposure("a", "x", at(1), at(1, 2)), Exposure("b", "x", at(28), None)], NOW)
        self.assertEqual((s.open, s.max_hours, s.max_is_open), (1, 60.0, True))

    def test_unknown_start_is_counted_but_left_out_of_the_arithmetic(self):
        s = stats([Exposure("a", "x", None, at(2)), Exposure("b", "x", at(1), at(1, 5))], NOW)
        self.assertEqual((s.count, s.unknown_start, s.max_hours), (2, 1, 5.0))

    def test_no_known_start_at_all_is_not_measured(self):
        s = stats([Exposure("a", "x", None, None)], NOW)
        self.assertEqual((s.median_hours, s.p95_hours, s.max_hours), (None, None, None))


class InputTests(unittest.TestCase):
    def _write(self, name, text):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / name
        path.write_text(text, encoding="utf-8")
        return path

    def test_csv_with_dates_and_zones(self):
        path = self._write("log.csv", "id,kind,exploitable_at,neutralised_at\na,vuln,2026-11-02T09:00:00Z,2026-11-02T15:30:00Z\n"
                                     "b,credential,2026-10-01,\n")
        exposures = load_exposures(path)
        self.assertEqual([(e.id, e.end is None) for e in exposures], [("a", False), ("b", True)])

    def test_json_wrapped_in_an_object(self):
        path = self._write("log.json", json.dumps({"exposures": [{"id": "a", "exploitable_at": "2026-11-01",
                                                                 "neutralised_at": "2026-11-02"}]}))
        self.assertEqual(load_exposures(path)[0].kind, "unspecified")

    def test_missing_columns_are_refused(self):
        with self.assertRaises(WindowInputError):
            load_exposures(self._write("log.csv", "name,opened\na,2026-11-01\n"))

    def test_a_time_that_is_not_iso_is_refused(self):
        with self.assertRaises(WindowInputError):
            load_exposures(self._write("log.csv", "id,kind,exploitable_at,neutralised_at\na,x,last tuesday,\n"))

    def test_neutralised_before_exploitable_is_refused(self):
        with self.assertRaises(WindowInputError):
            load_exposures(self._write("log.csv", "id,kind,exploitable_at,neutralised_at\na,x,2026-11-05,2026-11-01\n"))

    def test_report_says_open_exposures_make_lower_bounds(self):
        report = build_report([Exposure("a", "x", at(1), None)], NOW, "test")
        self.assertIn("lower bounds", render_window_text(report, "0.0.0"))


if __name__ == "__main__":
    unittest.main()
