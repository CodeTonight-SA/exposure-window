"""Unit tests for the parsing helpers behind the checks."""
import os
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from exposure_window.checks import drills, iac, secrets
from exposure_window.files import load_repo


class TerraformReadingTests(unittest.TestCase):
    def test_block_end_skips_braces_inside_strings(self):
        text = 'resource "x" "y" { name = "a } b" inner { k = 1 } }\ntrailing'
        start = text.index("{")
        self.assertEqual(text[:iac.block_end(text, start)], text.split("\n")[0])

    def test_port_spec_reads_single_ports_ranges_and_wildcards(self):
        self.assertEqual(iac.port_spec("22"), (22, 22))
        self.assertEqual(iac.port_spec("80-443"), (80, 443))
        self.assertIsNone(iac.port_spec("*"))

    def test_all_protocol_rule_covers_every_port(self):
        rule = iac.Rule("x:1", "x", "ingress", True, iac._aws_ports('protocol = "-1"\nfrom_port = 0\nto_port = 0'))
        self.assertTrue(rule.covers(3389))

    def test_azure_deny_rule_is_ignored(self):
        body = 'access = "Deny"\ndirection = "Inbound"\nsource_address_prefix = "*"\ndestination_port_range = "22"'
        self.assertEqual(iac._azure_rule("a:1", "nsg", body), [])

    def test_azure_allow_rule_from_internet_is_world_open(self):
        body = ('access = "Allow"\ndirection = "Inbound"\nsource_address_prefix = "Internet"\n'
                'destination_port_range = "3389"')
        [rule] = iac._azure_rule("a:1", "nsg", body)
        self.assertTrue(rule.world and rule.covers(3389))


class ContainerReadingTests(unittest.TestCase):
    def test_image_pinning(self):
        self.assertTrue(iac.is_unpinned("nginx"))
        self.assertTrue(iac.is_unpinned("registry.example.com:5000/team/app"))
        self.assertTrue(iac.is_unpinned("nginx:latest"))
        self.assertFalse(iac.is_unpinned("nginx:1.27.3"))
        self.assertFalse(iac.is_unpinned("nginx@sha256:" + "0" * 64))
        self.assertIsNone(iac.is_unpinned("${BASE_IMAGE}"))

    def test_build_stage_reference_is_not_an_image(self):
        text = "FROM python:3.12.8-slim AS build\nFROM build\n"
        self.assertEqual([image for _, image in iac._dockerfile_refs("Dockerfile", text)], ["python:3.12.8-slim"])

    def test_default_deny_egress_detection(self):
        deny = "kind: NetworkPolicy\nspec:\n  podSelector: {}\n  policyTypes:\n    - Egress\n"
        allow = deny + "  egress:\n    - to:\n        - ipBlock:\n            cidr: 10.0.0.0/8\n"
        self.assertTrue(iac.is_default_deny_egress(deny))
        self.assertFalse(iac.is_default_deny_egress(allow))


class SecretHeuristicTests(unittest.TestCase):
    def test_references_and_placeholders_are_not_credentials(self):
        for value in ("${CONFIG_VALUE}", "{{ config_value }}", "<your-value-here>", "%(value)s", "password-input"):
            self.assertFalse(secrets.plausible_credential(value), value)

    def test_mixed_values_are_credentials(self):
        self.assertTrue(secrets.plausible_credential("Fixture-Only-0000"))

    def test_front_end_bundle_detection(self):
        self.assertTrue(secrets.is_front_end_bundle("web/public/app.js"))
        self.assertTrue(secrets.is_front_end_bundle("dist/main.mjs"))
        self.assertFalse(secrets.is_front_end_bundle("server/app.js"))
        self.assertFalse(secrets.is_front_end_bundle("public/readme.md"))


class DrillLogTests(unittest.TestCase):
    def test_parse_time_accepts_dates_zones_and_z(self):
        self.assertEqual(drills.parse_time("2026-11-02"), datetime(2026, 11, 2, tzinfo=timezone.utc))
        self.assertEqual(drills.parse_time("2026-11-02T09:30:00Z"), datetime(2026, 11, 2, 9, 30, tzinfo=timezone.utc))
        self.assertEqual(drills.parse_time("2026-11-02T11:30:00+02:00"),
                         datetime(2026, 11, 2, 9, 30, tzinfo=timezone.utc))
        self.assertIsNone(drills.parse_time("yesterday"))

    def test_bad_rows_are_skipped_and_counted(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / drills.DRILL_LOG
            log.write_text("date,kind,system,minutes,result,notes\n2026-11-20,containment,a,9,pass,\n"
                           "soon,containment,b,9,pass,\n2026-11-21,party,c,9,pass,\n", encoding="utf-8")
            loaded, skipped = drills.read_drills(log)
        self.assertEqual((len(loaded), skipped), (1, 2))

    def test_a_failed_restore_does_not_count_as_a_restore(self):
        now = datetime(2026, 11, 30, tzinfo=timezone.utc)
        rows = [drills.Drill(datetime(2026, 11, 1, tzinfo=timezone.utc), "restore", "db", 30, "fail")]
        self.assertEqual(drills._restore(rows, now, "log").id, "recovery.restore-not-recorded")


class ContainmentDrillTests(unittest.TestCase):
    NOW = datetime(2026, 11, 30, tzinfo=timezone.utc)

    def latest(self, result, minutes):
        rows = [drills.Drill(datetime(2026, 11, 20, tzinfo=timezone.utc), "containment", "payments", minutes, result)]
        return drills._containment(rows, self.NOW, "log")

    def test_a_failed_recent_drill_needs_action(self):
        self.assertEqual((self.latest("fail", 9).id, self.latest("fail", 9).status), ("response.drill-failed", "check"))

    def test_a_slow_recent_drill_misses_the_15_minute_target(self):
        finding = self.latest("pass", 45)
        self.assertEqual((finding.id, finding.status), ("response.drill-slow", "check"))
        self.assertIn("45 minutes", finding.title)

    def test_a_fast_passing_recent_drill_passes(self):
        self.assertEqual(self.latest("pass", 12).id, "response.drill-recent")


class FileListingTests(unittest.TestCase):
    def test_ignore_file_and_dependency_folders_are_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "keep.tf").write_text("x", encoding="utf-8")
            (root / "node_modules").mkdir()
            (root / "node_modules" / "skip.js").write_text("x", encoding="utf-8")
            (root / "fixtures").mkdir()
            (root / "fixtures" / "skip.tf").write_text("x", encoding="utf-8")
            (root / ".exposure-window-ignore").write_text("# comment\nfixtures/*\n", encoding="utf-8")
            files = load_repo(root).files
        self.assertEqual(sorted(files), [".exposure-window-ignore", "keep.tf"])

    @unittest.skipIf(os.name == "nt", "creating symlinks needs extra rights on Windows")
    def test_symlinks_are_never_followed(self):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as outside:
            target = Path(outside) / "elsewhere.txt"
            target.write_text("outside the folder", encoding="utf-8")
            (Path(tmp) / "link.txt").symlink_to(target)
            repo = load_repo(Path(tmp))
            self.assertIsNone(repo.text("link.txt"))

    def test_binary_files_are_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "blob.bin").write_bytes(b"\x00\x01binary")
            self.assertIsNone(load_repo(Path(tmp)).text("blob.bin"))


if __name__ == "__main__":
    unittest.main()
