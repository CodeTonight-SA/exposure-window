"""The `edge` command: is each host you name behind an edge, and does its origin answer directly?

It makes only the requests a web browser makes. For each host it does one DNS
lookup and sends one HTTPS request for `/`, reading the response headers.
With --origin it also connects straight to the origin address you give, on
ports 443 and 80, and sends one request carrying the host's name, to see
whether the origin answers without the edge. It reads only the first bytes of
the reply. It never probes paths and never sends anything else.

Name only hosts you run, or hosts you have permission to test. This is the
only module in the package allowed to open network connections
(tests/test_guards.py enforces that).
"""
from __future__ import annotations

import http.client
import ipaddress
import re
import socket
import ssl
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Tuple

from . import __version__
from .model import CHECK, FAIL, NOT_MEASURED, PASS, Finding

USER_AGENT = f"exposure-window/{__version__} (+https://github.com/CodeTonight-SA/exposure-window)"
MAX_HOSTS = 20
TIMEOUT_SECONDS = 10.0
ORIGIN_PORTS = (443, 80)
LABEL = r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
HOST_RE = re.compile(rf"^(?=.{{1,253}}$){LABEL}(?:\.{LABEL})+$")

# (provider, response header, text the header's value must contain; "" means the header alone is enough)
SIGNATURES: Tuple[Tuple[str, str, str], ...] = (
    ("Cloudflare", "cf-ray", ""),
    ("Cloudflare", "server", "cloudflare"),
    ("Amazon CloudFront", "x-amz-cf-id", ""),
    ("Amazon CloudFront", "via", "cloudfront"),
    ("Akamai", "server", "akamaighost"),
    ("Akamai", "akamai-grn", ""),
    ("Fastly", "x-fastly-request-id", ""),
    ("Fastly", "x-served-by", "cache-"),
    ("Azure Front Door", "x-azure-ref", ""),
    ("a Google Cloud load balancer (Cloud Armor not confirmed)", "via", "google"),
    ("Imperva", "x-iinfo", ""),
    ("Imperva", "x-cdn", "imperva"),
    ("Sucuri", "x-sucuri-id", ""),
    ("Vercel", "x-vercel-id", ""),
    ("Netlify", "x-nf-request-id", ""),
)


class EdgeUsageError(ValueError):
    """A host name or origin address that the command refuses before any request is made."""


def resolve(host: str) -> List[str]:
    """The addresses a host name resolves to. Raises OSError when it does not resolve."""
    return sorted({info[4][0] for info in socket.getaddrinfo(host, 443, proto=socket.IPPROTO_TCP)})


def fetch_headers(host: str) -> Optional[Dict[str, str]]:
    """The response headers for one HTTPS request for `/`, or None when the request fails."""
    conn = http.client.HTTPSConnection(host, 443, timeout=TIMEOUT_SECONDS, context=ssl.create_default_context())
    try:
        conn.request("GET", "/", headers={"User-Agent": USER_AGENT, "Accept": "*/*"})
        return {name.lower(): value for name, value in conn.getresponse().getheaders()}
    except (OSError, http.client.HTTPException):
        return None
    finally:
        conn.close()


def _reachability_context() -> ssl.SSLContext:
    """TLS for a reachability probe only: the reply's first bytes are read and nothing in it is trusted."""
    context = ssl.create_default_context()
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    return context


def origin_answers(host: str, address: str, port: int) -> bool:
    """True when the origin address answers an HTTP request for the host directly, on this port."""
    request = f"GET / HTTP/1.1\r\nHost: {host}\r\nUser-Agent: {USER_AGENT}\r\nConnection: close\r\n\r\n".encode()
    try:
        with socket.create_connection((address, port), timeout=TIMEOUT_SECONDS) as raw:
            stream = _reachability_context().wrap_socket(raw, server_hostname=host) if port == 443 else raw
            stream.sendall(request)
            return stream.recv(16).startswith(b"HTTP/")
    except OSError:
        return False


@dataclass
class Network:
    """The three network operations the command uses. Tests replace them with fakes."""

    resolve: Callable[[str], List[str]] = resolve
    fetch_headers: Callable[[str], Optional[Dict[str, str]]] = fetch_headers
    origin_answers: Callable[[str, str, int], bool] = origin_answers
    ports: Tuple[int, ...] = field(default=ORIGIN_PORTS)


def clean_host(text: str) -> str:
    """A bare host name from what a person typed, such as `https://www.example.com/`."""
    host = re.sub(r"^[a-z]+://", "", text.strip(), flags=re.I).split("/", 1)[0].split(":", 1)[0].lower()
    if not HOST_RE.match(host):
        raise EdgeUsageError(f"{text!r} is not a host name")
    return host


def clean_origin(text: str) -> str:
    try:
        return str(ipaddress.ip_address(text.strip()))
    except ValueError:
        raise EdgeUsageError(f"{text!r} is not an IP address") from None


def edge_signature(headers: Dict[str, str]) -> Optional[Tuple[str, str]]:
    """(provider, header) for the first edge signature in the headers, or None."""
    return next(((provider, name) for provider, name, needle in SIGNATURES
                 if name in headers and needle in headers[name].lower()), None)


def _edge_finding(host: str, headers: Optional[Dict[str, str]]) -> Finding:
    if headers is None:
        return Finding("edge.host-unreachable", NOT_MEASURED, f"{host} did not answer an HTTPS request", host)
    signature = edge_signature(headers)
    if signature is None:
        return Finding("edge.host-no-edge", CHECK, f"{host} shows no known edge signature", host)
    return Finding("edge.host-behind-edge", PASS, f"{host} answers through {signature[0]}", host,
                   f"response header `{signature[1]}`")


def _origin_finding(host: str, origin: str, network: Network) -> Finding:
    open_ports = [port for port in network.ports if network.origin_answers(host, origin, port)]
    if open_ports:
        return Finding("edge.origin-answers", FAIL,
                       f"The origin {origin} answers direct requests for {host} on port {', '.join(map(str, open_ports))}",
                       host)
    return Finding("edge.origin-silent", PASS,
                   f"The origin {origin} did not answer direct requests for {host} from this network", host)


def check_edge_host(host: str, origin: Optional[str], network: Network) -> List[Finding]:
    try:
        network.resolve(host)
    except OSError:
        return [Finding("edge.host-unreachable", NOT_MEASURED, f"{host} could not be resolved", host)]
    findings = [_edge_finding(host, network.fetch_headers(host))]
    return findings + ([_origin_finding(host, origin, network)] if origin else [])


def run_edge(hosts: List[str], origin: Optional[str] = None, network: Optional[Network] = None) -> List[Finding]:
    """Check each host. Raises EdgeUsageError before any request when the input is not acceptable."""
    if not hosts or len(hosts) > MAX_HOSTS:
        raise EdgeUsageError(f"name between 1 and {MAX_HOSTS} hosts")
    if origin and len(hosts) != 1:
        raise EdgeUsageError("--origin needs exactly one host")
    cleaned = [clean_host(h) for h in hosts]
    address = clean_origin(origin) if origin else None
    network = network or Network()
    return [f for host in cleaned for f in check_edge_host(host, address, network)]
