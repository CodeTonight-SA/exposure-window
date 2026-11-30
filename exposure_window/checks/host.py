"""Checks on the machine running the kit: EDR, a security service edge client,
automatic updates and plaintext cloud keys.

Everything here reads local state only: the process list, update settings and
the presence of credential files in the home folder. Key files are counted,
never printed, and paths are shown relative to the home folder (~/...), so a
report holds no user name. The command runner and the home folder are passed
in, so tests can replace both.
"""
from __future__ import annotations

import csv
import io
import platform
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

from ..model import CHECK, FAIL, NOT_MEASURED, PASS, Finding

THIS_MACHINE = "this machine"
Runner = Callable[[Sequence[str]], Optional[str]]

# Process-name fragments, lower case. A missing product is a missed detection,
# never a false alarm, and the finding says the list is fixed.
EDR_AGENTS: Dict[str, Tuple[str, ...]] = {
    "CrowdStrike Falcon": ("falcond", "falcon-sensor", "csfalconservice", "com.crowdstrike.falcon"),
    "Microsoft Defender for Endpoint": ("wdavdaemon", "mssense"),
    "SentinelOne": ("sentineld", "sentinelagent", "s1-agent"),
    "Sophos": ("sophosscand", "sophos endpoint", "sophoshealth", "savservice"),
    "VMware Carbon Black": ("cbagentd", "cbdefense", "cbosxsensorservice"),
    "Palo Alto Networks Cortex XDR": ("cyserver", "cortex-xdr", "traps_pmd"),
    "Elastic Defend": ("elastic-endpoint",),
    "Trend Micro": ("ds_agent", "tmccsf", "ntrtscan"),
    "Cisco Secure Endpoint": ("ampdaemon",),
    "Wazuh": ("wazuh-agentd",),
}
SSE_CLIENTS: Dict[str, Tuple[str, ...]] = {
    "Zscaler Client Connector": ("zscaler", "zsatunnel", "zstunnel"),
    "Netskope Client": ("stagentsvc", "stagentui", "netskope"),
    "Cloudflare WARP": ("warp-svc", "cloudflarewarp", "cloudflare warp"),
    "Palo Alto Networks GlobalProtect": ("pangps", "pangpa", "globalprotect"),
    "Cisco Secure Client": ("vpnagentd", "acumbrellaagent", "csc_umbrellaagent"),
    "Microsoft Global Secure Access": ("globalsecureaccess",),
}
MAC_UPDATE_DOMAINS = ("/Library/Managed Preferences/com.apple.SoftwareUpdate",
                      "/Library/Preferences/com.apple.SoftwareUpdate")
MAC_UPDATE_KEYS = ("AutomaticCheckEnabled", "CriticalUpdateInstall")
APT_AUTO_UPGRADES = "/etc/apt/apt.conf.d/20auto-upgrades"
DNF_TIMERS = ("dnf-automatic.timer", "dnf-automatic-install.timer", "dnf5-automatic.timer")
WINDOWS_AU_KEY = r"HKLM\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU"


def run_command(argv: Sequence[str]) -> Optional[str]:
    """Run a local command and return its output, or None when it fails or is missing."""
    try:
        out = subprocess.run(list(argv), capture_output=True, text=True, timeout=20, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout if out.returncode == 0 else None


@dataclass
class HostProbe:
    """What the host checks may look at. Tests pass a fake runner and home folder."""

    run: Runner = run_command
    home: Path = field(default_factory=Path.home)
    system: str = field(default_factory=platform.system)

    def processes(self) -> List[str]:
        if self.system == "Windows":
            return _windows_processes(self.run(["tasklist", "/fo", "csv", "/nh"]) or "")
        return [line.strip().rsplit("/", 1)[-1].lower() for line in (self.run(["ps", "-A", "-o", "comm="]) or "").splitlines()
                if line.strip()]


def _windows_processes(output: str) -> List[str]:
    rows = csv.reader(io.StringIO(output))
    return [row[0].strip().lower() for row in rows if row]


def find_product(processes: List[str], products: Dict[str, Tuple[str, ...]]) -> Optional[str]:
    """The first product with a process whose name contains one of its fragments."""
    joined = "\n".join(processes)
    return next((name for name, fragments in products.items() if any(f in joined for f in fragments)), None)


def edr_finding(processes: List[str]) -> Finding:
    product = find_product(processes, EDR_AGENTS)
    if product:
        return Finding("response.host-edr", PASS, f"EDR agent running: {product}", THIS_MACHINE)
    return Finding("response.host-no-edr", CHECK, "No known EDR agent process found", THIS_MACHINE)


def sse_finding(processes: List[str]) -> Finding:
    product = find_product(processes, SSE_CLIENTS)
    if product:
        return Finding("egress.host-sse-client", PASS, f"Security service edge client running: {product}", THIS_MACHINE)
    return Finding("egress.host-no-sse-client", CHECK, "No known security service edge client found", THIS_MACHINE)


# ---------------------------------------------------------------- automatic updates

def _mac_setting(probe: HostProbe, key: str) -> Optional[str]:
    values = (probe.run(["defaults", "read", domain, key]) for domain in MAC_UPDATE_DOMAINS)
    return next((v.strip() for v in values if v is not None and v.strip()), None)


def _mac_updates(probe: HostProbe) -> Optional[bool]:
    values = [_mac_setting(probe, key) for key in MAC_UPDATE_KEYS]
    if "0" in values:
        return False
    return True if all(v == "1" for v in values) else None


def _linux_updates(probe: HostProbe) -> Optional[bool]:
    apt = Path(APT_AUTO_UPGRADES)
    if apt.is_file():
        match = re.search(r'Unattended-Upgrade\s+"(\d+)"', apt.read_text(errors="replace"))
        return (match.group(1) != "0") if match else None
    enabled = [probe.run(["systemctl", "is-enabled", timer]) for timer in DNF_TIMERS]
    return True if any(e and e.strip() == "enabled" for e in enabled) else None


def _windows_updates(probe: HostProbe) -> Optional[bool]:
    out = probe.run(["reg", "query", WINDOWS_AU_KEY, "/v", "NoAutoUpdate"])
    if out is None:
        return None
    return not re.search(r"NoAutoUpdate\s+REG_DWORD\s+0x1\b", out)


UPDATE_READERS = {"Darwin": _mac_updates, "Linux": _linux_updates, "Windows": _windows_updates}


def updates_finding(probe: HostProbe) -> Finding:
    reader = UPDATE_READERS.get(probe.system)
    state = reader(probe) if reader else None
    if state is True:
        return Finding("patch.host-auto-updates-on", PASS, "Automatic security updates are on", THIS_MACHINE)
    if state is False:
        return Finding("patch.host-auto-updates-off", FAIL, "Automatic security updates are off", THIS_MACHINE)
    return Finding("patch.host-auto-updates-unknown", NOT_MEASURED,
                   "Automatic updates use the system default or could not be read", THIS_MACHINE)


# ---------------------------------------------------------------- plaintext cloud keys

def _count(path: Path, pattern: str) -> int:
    try:
        return len(re.findall(pattern, path.read_text(errors="replace"), re.M)) if path.is_file() else 0
    except OSError:
        return 0


def cloud_key_counts(home: Path) -> Dict[str, int]:
    """How many long-lived credentials each well-known file holds. Values are never read out."""
    gcloud = home / ".config" / "gcloud"
    legacy = sorted((gcloud / "legacy_credentials").glob("*/adc.json")) if (gcloud / "legacy_credentials").is_dir() else []
    counts = {
        "~/.aws/credentials": _count(home / ".aws" / "credentials", r"^\s*aws_secret_access_key\s*="),
        "~/.config/gcloud/application_default_credentials.json":
            _count(gcloud / "application_default_credentials.json", r'"(private_key|refresh_token)"\s*:'),
        "~/.config/gcloud/legacy_credentials": sum(_count(p, r'"(private_key|refresh_token)"\s*:') for p in legacy),
        "~/.kube/config": _count(home / ".kube" / "config", r"^\s*(client-key-data|token)\s*:"),
    }
    return {name: n for name, n in counts.items() if n}


def cloud_keys_finding(probe: HostProbe) -> Optional[Finding]:
    counts = cloud_key_counts(probe.home)
    if not counts:
        return None
    total = sum(counts.values())
    evidence = "; ".join(f"{n} in {name}" for name, n in counts.items())
    return Finding("blast.host-plaintext-cloud-keys", CHECK, f"{total} long-lived cloud credential(s) stored in plaintext",
                   THIS_MACHINE, evidence)


def check_host(probe: Optional[HostProbe] = None) -> List[Finding]:
    probe = probe or HostProbe()
    processes = probe.processes()
    findings = [edr_finding(processes), sse_finding(processes), updates_finding(probe)]
    keys = cloud_keys_finding(probe)
    return findings + ([keys] if keys else [])
