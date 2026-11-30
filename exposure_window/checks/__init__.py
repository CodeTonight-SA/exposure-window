"""Run every check on a folder and, unless asked not to, on this machine."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Optional

from ..files import load_repo
from ..model import CheckResult
from .drills import DRILL_LOG, check_drills
from .host import HostProbe, check_host
from .iac import check_iac
from .repo import check_repo
from .secrets import check_secrets


def _shown_path(path: Path, target: Path) -> str:
    """A path as the report shows it: relative to the target when inside it, else just the file name."""
    try:
        return path.resolve().relative_to(target.resolve()).as_posix()
    except ValueError:
        return path.name


def run_check(target: Path, now: datetime, include_host: bool = True, drills_path: Optional[Path] = None,
              probe: Optional[HostProbe] = None, label: Optional[str] = None) -> CheckResult:
    """Check a folder against the six controls. Nothing is changed and nothing is sent anywhere."""
    repo = load_repo(target)
    log = drills_path or target / DRILL_LOG
    findings = check_iac(repo) + check_repo(repo, now) + check_secrets(repo)
    findings += check_drills(log, now, where=_shown_path(log, target))
    if include_host:
        findings += check_host(probe)
    return CheckResult(target=label or str(target), generated_at=now, findings=findings)
