"""Host checks with a fake command runner and a fake home folder: nothing real is read."""
import tempfile
import unittest
from pathlib import Path

from exposure_window.checks.host import HostProbe, check_host, cloud_key_counts


def runner(responses):
    """A fake command runner: the first argv element picks the canned output, None means it failed."""
    def run(argv):
        return responses.get(argv[0])
    return run


class HostCheckTests(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.TemporaryDirectory()
        self.addCleanup(self.home.cleanup)

    def ids(self, probe):
        return {f.id: f.status for f in check_host(probe)}

    def test_known_agents_are_recognised(self):
        probe = HostProbe(run=runner({"ps": "/usr/sbin/falcond\nZscaler\n", "defaults": None}),
                          home=Path(self.home.name), system="Darwin")
        found = self.ids(probe)
        self.assertEqual(found["response.host-edr"], "pass")
        self.assertEqual(found["egress.host-sse-client"], "pass")

    def test_missing_agents_need_a_person_to_check(self):
        probe = HostProbe(run=runner({"ps": "bash\nlaunchd\n", "defaults": None}),
                          home=Path(self.home.name), system="Darwin")
        found = self.ids(probe)
        self.assertEqual(found["response.host-no-edr"], "check")
        self.assertEqual(found["egress.host-no-sse-client"], "check")

    def test_mac_updates_off_is_a_fail_and_unknown_is_not_measured(self):
        off = HostProbe(run=runner({"ps": "", "defaults": "0\n"}), home=Path(self.home.name), system="Darwin")
        unknown = HostProbe(run=runner({"ps": "", "defaults": None}), home=Path(self.home.name), system="Darwin")
        self.assertEqual(self.ids(off)["patch.host-auto-updates-off"], "fail")
        self.assertEqual(self.ids(unknown)["patch.host-auto-updates-unknown"], "not_measured")

    def test_windows_policy_turning_updates_off_is_read(self):
        out = "    NoAutoUpdate    REG_DWORD    0x1\n"
        probe = HostProbe(run=runner({"tasklist": '"MsSense.exe","1"\n', "reg": out}),
                          home=Path(self.home.name), system="Windows")
        found = self.ids(probe)
        self.assertEqual(found["patch.host-auto-updates-off"], "fail")
        self.assertEqual(found["response.host-edr"], "pass")


class CloudKeyTests(unittest.TestCase):
    def test_keys_are_counted_and_never_printed(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / ".aws").mkdir()
            (home / ".aws" / "credentials").write_text(
                "[a]\naws_secret_access_key = FixtureValueOne\n[b]\naws_secret_access_key = FixtureValueTwo\n",
                encoding="utf-8")
            counts = cloud_key_counts(home)
            [finding] = [f for f in check_host(HostProbe(run=runner({}), home=home, system="Linux"))
                         if f.id == "blast.host-plaintext-cloud-keys"]
        self.assertEqual(counts, {"~/.aws/credentials": 2})
        self.assertNotIn("FixtureValue", finding.evidence + finding.title)
        self.assertIn("~/.aws/credentials", finding.evidence)

    def test_no_key_files_means_no_finding(self):
        with tempfile.TemporaryDirectory() as tmp:
            findings = check_host(HostProbe(run=runner({}), home=Path(tmp), system="Linux"))
        self.assertNotIn("blast.host-plaintext-cloud-keys", {f.id for f in findings})


if __name__ == "__main__":
    unittest.main()
