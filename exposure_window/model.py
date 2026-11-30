"""The shapes every check returns: a finding and the result of a whole check run."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import List

FAIL = "fail"
CHECK = "check"
PASS = "pass"
NOT_MEASURED = "not_measured"

STATUSES = (FAIL, CHECK, NOT_MEASURED, PASS)
STATUS_LABELS = {FAIL: "FAIL", CHECK: "CHECK", NOT_MEASURED: "NOT MEASURED", PASS: "PASS"}
# A finding that needs a person to act. A run with any of these exits 1.
ACTION_STATUSES = (FAIL, CHECK)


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


@dataclass
class CheckResult:
    """Everything one `check` run found, in the order the checks ran."""

    target: str
    generated_at: datetime
    findings: List[Finding] = field(default_factory=list)

    def count(self, status: str) -> int:
        return sum(1 for f in self.findings if f.status == status)

    def needs_action(self) -> bool:
        return any(f.status in ACTION_STATUSES for f in self.findings)
