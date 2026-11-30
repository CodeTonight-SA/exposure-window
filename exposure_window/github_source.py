"""Exposures from a GitHub repository's security alerts, read through the GitHub CLI (`gh`).

`gh` must already be installed and signed in. This module only reads: it runs
`gh api` with GET requests. The mapping from alert to exposure follows the table
in docs/measures.md:

- A Dependabot alert starts when GitHub raised it. It ends when it was fixed,
  dismissed as inaccurate or as vulnerable code that is not used, or
  auto-dismissed. Dismissed as a tolerable risk, for lack of time, or because a
  fix has started, it still counts as open.
- A secret scanning alert starts when GitHub raised it and ends when the secret
  was revoked. "Won't fix" counts as open. Alerts closed as a false positive,
  as test data, or because the detection pattern changed are left out.

An alert source that cannot be read is reported as not measured, never as zero.
"""
from __future__ import annotations

import json
import re
import subprocess
from typing import Callable, List, Optional, Sequence, Tuple

from .checks.drills import parse_time
from .window import Exposure

REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
DEPENDABOT_CLOSED_BY_DISMISSAL = frozenset({"inaccurate", "not_used"})
SECRET_LEFT_OUT = frozenset({"false_positive", "used_in_tests", "pattern_deleted", "pattern_edited"})
Runner = Callable[[Sequence[str]], Tuple[int, str, str]]


def run_gh(argv: Sequence[str]) -> Tuple[int, str, str]:
    """(exit code, stdout, stderr) for one gh command; exit code 127 when gh is not installed."""
    try:
        out = subprocess.run(list(argv), capture_output=True, text=True, timeout=120, check=False)
    except FileNotFoundError:
        return 127, "", "the GitHub CLI (gh) is not installed"
    except (OSError, subprocess.SubprocessError) as exc:
        return 1, "", str(exc)
    return out.returncode, out.stdout, out.stderr


def _why_unreadable(stderr: str) -> str:
    status = re.search(r"HTTP (\d{3})", stderr)
    if status and status.group(1) in ("403", "404"):
        return f"HTTP {status.group(1)}: not enabled for this repository, or your account cannot read it"
    return (stderr.strip().splitlines() or ["gh failed"])[-1][:200]


def fetch_alerts(repo: str, endpoint: str, runner: Runner) -> Tuple[Optional[List[dict]], str]:
    """(alerts, "") when readable, or (None, reason) when not."""
    argv = ["gh", "api", "--paginate", "--jq", ".[]", f"repos/{repo}/{endpoint}?per_page=100"]
    code, out, err = runner(argv)
    if code != 0:
        return None, _why_unreadable(err)
    try:
        return [json.loads(line) for line in out.splitlines() if line.strip()], ""
    except ValueError:
        return None, "gh returned output that is not JSON"


def dependabot_exposure(alert: dict) -> Exposure:
    state, reason = alert.get("state"), alert.get("dismissed_reason")
    end_text = {"fixed": alert.get("fixed_at"), "auto_dismissed": alert.get("auto_dismissed_at")}.get(state)
    if state == "dismissed" and reason in DEPENDABOT_CLOSED_BY_DISMISSAL:
        end_text = alert.get("dismissed_at")
    return Exposure(f"dependabot#{alert.get('number')}", "Dependabot alert",
                    parse_time(alert.get("created_at") or ""), parse_time(end_text or ""))


def secret_exposure(alert: dict) -> Optional[Exposure]:
    resolution = alert.get("resolution")
    if resolution in SECRET_LEFT_OUT:
        return None
    end_text = alert.get("resolved_at") if resolution == "revoked" else None
    return Exposure(f"secret-scanning#{alert.get('number')}", "secret scanning alert",
                    parse_time(alert.get("created_at") or ""), parse_time(end_text or ""))


def load_github(repo: str, runner: Runner = run_gh) -> Tuple[List[Exposure], List[str]]:
    """(exposures, not-measured notes) for one repository's Dependabot and secret scanning alerts."""
    if not REPO_RE.match(repo):
        raise ValueError(f"{repo!r} is not OWNER/REPO")
    exposures: List[Exposure] = []
    notes: List[str] = []
    dependabot, why = fetch_alerts(repo, "dependabot/alerts", runner)
    if dependabot is None:
        notes.append(f"Dependabot alerts ({why})")
    exposures += [dependabot_exposure(a) for a in dependabot or []]
    secrets, why = fetch_alerts(repo, "secret-scanning/alerts", runner)
    if secrets is None:
        notes.append(f"secret scanning alerts ({why})")
    exposures += [e for e in (secret_exposure(a) for a in secrets or []) if e is not None]
    return exposures, notes
