"""The shapes every check returns: a finding and the result of a whole check run."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Tuple

FAIL = "fail"
CHECK = "check"
PASS = "pass"
NOT_MEASURED = "not_measured"

STATUSES = (FAIL, CHECK, NOT_MEASURED, PASS)
STATUS_LABELS = {FAIL: "FAIL", CHECK: "CHECK", NOT_MEASURED: "NOT MEASURED", PASS: "PASS"}
# A finding that needs a person to act. A run with any of these exits 1.
ACTION_STATUSES = (FAIL, CHECK)
# The place a finding about the machine running the kit points at.
THIS_MACHINE = "this machine"


@dataclass(frozen=True)
class Finding:
    """One observation about one control.

    `where` is a repository-relative path with a line number, or a short label
    such as "this machine". `evidence` is a short, safe description: it never
    holds a secret, only a digest, a count or a setting name.
    """

    id: str
    status: str
    title: str
    where: str = ""
    evidence: str = ""

    def __post_init__(self) -> None:
        if self.status not in STATUSES:
            raise ValueError(f"unknown status {self.status!r} for {self.id}")


def place_key(where: str) -> Tuple[str, int]:
    """Sort key for a place: the path, then the line as a number, so line 9 comes before line 14."""
    path, separator, line = where.rpartition(":")
    return (path, int(line)) if separator and line.isdigit() else (where, 0)


@dataclass
class CheckResult:
    """Everything one run found, in the order the checks ran.

    `scope` names the controls a report covers; empty means all six. The `edge`
    command, for example, covers only the first.
    """

    target: str
    generated_at: datetime
    findings: List[Finding] = field(default_factory=list)
    scope: Tuple[str, ...] = ()

    def count(self, status: str) -> int:
        return sum(1 for f in self.findings if f.status == status)

    def needs_action(self) -> bool:
        return any(f.status in ACTION_STATUSES for f in self.findings)
