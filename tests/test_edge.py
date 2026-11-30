"""The edge command with a fake network: no test here makes a real request."""
import unittest

from exposure_window.edge import EdgeUsageError, Network, clean_host, clean_origin, run_edge


def fake_network(addresses=("192.0.2.10",), headers=None, answering_ports=()):
    def resolve(host):
        if addresses is None:
            raise OSError("no such host")
        return list(addresses)
    return Network(resolve=resolve, fetch_headers=lambda host: headers,
                   origin_answers=lambda host, address, port: port in answering_ports)


def outcome(findings):
    return [(f.id, f.status) for f in findings]


class EdgeFindingTests(unittest.TestCase):
    def test_cloudflare_headers_pass(self):
        [finding] = run_edge(["www.example.com"], network=fake_network(headers={"cf-ray": "8f0", "server": "cloudflare"}))
        self.assertEqual((finding.id, finding.status), ("edge.host-behind-edge", "pass"))
        self.assertIn("Cloudflare", finding.title)
        self.assertIn("cf-ray", finding.evidence)

    def test_no_known_signature_needs_a_check(self):
        findings = run_edge(["www.example.com"], network=fake_network(headers={"server": "nginx"}))
        self.assertEqual(outcome(findings), [("edge.host-no-edge", "check")])

    def test_unresolvable_host_is_not_measured(self):
        findings = run_edge(["www.example.com"], network=fake_network(addresses=None))
        self.assertEqual(outcome(findings), [("edge.host-unreachable", "not_measured")])

    def test_host_with_no_https_answer_is_not_measured(self):
        findings = run_edge(["www.example.com"], network=fake_network(headers=None))
        self.assertEqual(outcome(findings), [("edge.host-unreachable", "not_measured")])

    def test_origin_that_answers_directly_fails(self):
        net = fake_network(headers={"x-amz-cf-id": "abc"}, answering_ports=(443,))
        findings = run_edge(["www.example.com"], origin="192.0.2.20", network=net)
        self.assertEqual(outcome(findings), [("edge.host-behind-edge", "pass"), ("edge.origin-answers", "fail")])
        self.assertIn("port 443", findings[1].title)

    def test_silent_origin_passes(self):
        findings = run_edge(["www.example.com"], origin="192.0.2.20", network=fake_network(headers={"via": "1.1 google"}))
        self.assertEqual(findings[-1].id, "edge.origin-silent")


class EdgeInputTests(unittest.TestCase):
    def test_host_is_cleaned_from_a_url(self):
        self.assertEqual(clean_host("https://WWW.Example.com:8443/path?q=1"), "www.example.com")

    def test_non_hosts_are_refused_before_any_request(self):
        for text in ("not a host", "localhost", "-bad.example.com", "a..example.com"):
            with self.assertRaises(EdgeUsageError, msg=text):
                clean_host(text)

    def test_origin_must_be_an_ip_address(self):
        self.assertEqual(clean_origin(" 2001:db8::1 "), "2001:db8::1")
        with self.assertRaises(EdgeUsageError):
            clean_origin("origin.example.com")

    def test_origin_needs_exactly_one_host(self):
        with self.assertRaises(EdgeUsageError):
            run_edge(["a.example.com", "b.example.com"], origin="192.0.2.1", network=fake_network())

    def test_at_most_twenty_hosts(self):
        hosts = [f"h{i}.example.com" for i in range(21)]
        with self.assertRaises(EdgeUsageError):
            run_edge(hosts, network=fake_network())


if __name__ == "__main__":
    unittest.main()
