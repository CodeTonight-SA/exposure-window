"""GitHub alerts with a fake gh runner: the mapping rules from docs/measures.md, and read-only use of gh."""
import json
import unittest

from exposure_window.github_source import load_github

DEPENDABOT = [
    {"number": 1, "state": "fixed", "created_at": "2026-11-01T00:00:00Z", "fixed_at": "2026-11-02T00:00:00Z"},
    {"number": 2, "state": "dismissed", "dismissed_reason": "not_used", "created_at": "2026-11-01T00:00:00Z",
     "dismissed_at": "2026-11-03T00:00:00Z"},
    {"number": 3, "state": "dismissed", "dismissed_reason": "tolerable_risk", "created_at": "2026-11-01T00:00:00Z",
     "dismissed_at": "2026-11-03T00:00:00Z"},
    {"number": 4, "state": "auto_dismissed", "created_at": "2026-11-01T00:00:00Z",
     "auto_dismissed_at": "2026-11-04T00:00:00Z"},
    {"number": 5, "state": "open", "created_at": "2026-11-20T00:00:00Z"},
]
SECRETS = [
    {"number": 1, "state": "resolved", "resolution": "revoked", "created_at": "2026-11-01T00:00:00Z",
     "resolved_at": "2026-11-01T06:00:00Z"},
    {"number": 2, "state": "resolved", "resolution": "wont_fix", "created_at": "2026-11-01T00:00:00Z",
     "resolved_at": "2026-11-02T00:00:00Z"},
    {"number": 3, "state": "resolved", "resolution": "false_positive", "created_at": "2026-11-01T00:00:00Z",
     "resolved_at": "2026-11-02T00:00:00Z"},
]


def lines(items):
    return "\n".join(json.dumps(i) for i in items) + "\n"


class FakeGh:
    def __init__(self, dependabot=(0, lines(DEPENDABOT), ""), secrets=(0, lines(SECRETS), "")):
        self.calls = []
        self.answers = {"dependabot/alerts": dependabot, "secret-scanning/alerts": secrets}

    def __call__(self, argv):
        self.calls.append(list(argv))
        return next(answer for endpoint, answer in self.answers.items() if endpoint in argv[-1])


class MappingTests(unittest.TestCase):
    def setUp(self):
        self.gh = FakeGh()
        exposures, self.notes = load_github("owner/repo", runner=self.gh)
        self.by_id = {e.id: e for e in exposures}

    def test_dependabot_endings_follow_the_rules(self):
        open_ids = {i for i, e in self.by_id.items() if e.end is None and i.startswith("dependabot")}
        self.assertEqual(open_ids, {"dependabot#3", "dependabot#5"})

    def test_secret_alerts_end_only_when_revoked_and_false_positives_are_left_out(self):
        secrets = {i: e.end is None for i, e in self.by_id.items() if i.startswith("secret")}
        self.assertEqual(secrets, {"secret-scanning#1": False, "secret-scanning#2": True})

    def test_gh_is_only_asked_to_read(self):
        writes = [c for c in self.gh.calls if {"-X", "--method", "-f", "-F", "--field", "--input"} & set(c)]
        self.assertEqual((writes, self.notes), ([], []))
        self.assertTrue(all(c[:2] == ["gh", "api"] for c in self.gh.calls))


class UnreadableTests(unittest.TestCase):
    def test_a_disabled_source_is_not_measured_and_the_other_still_counts(self):
        gh = FakeGh(dependabot=(1, "", "gh: Not Found (HTTP 404)"))
        exposures, notes = load_github("owner/repo", runner=gh)
        self.assertEqual(len(notes), 1)
        self.assertIn("HTTP 404", notes[0])
        self.assertTrue(exposures and all(e.id.startswith("secret") for e in exposures))

    def test_missing_gh_is_not_measured(self):
        gh = FakeGh(dependabot=(127, "", "the GitHub CLI (gh) is not installed"),
                    secrets=(127, "", "the GitHub CLI (gh) is not installed"))
        exposures, notes = load_github("owner/repo", runner=gh)
        self.assertEqual((exposures, len(notes)), ([], 2))

    def test_repository_name_is_checked_before_gh_runs(self):
        gh = FakeGh()
        with self.assertRaises(ValueError):
            load_github("owner/repo; rm -rf /", runner=gh)
        self.assertEqual(gh.calls, [])


if __name__ == "__main__":
    unittest.main()
