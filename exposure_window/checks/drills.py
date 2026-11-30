"""The drill log: containment and restore drills, and the checks on how recent they are.

The log is a CSV file, `exposure-window-drills.csv` at the root of the folder
under check, with these columns:

    date,kind,system,minutes,result,notes

`date` is an ISO date or date-time, `kind` is `containment` or `restore`, and
`result` is `pass` or `fail`. A row that does not parse is skipped and counted.

With no log at all, both drill checks report "not measured": the scan cannot
see drills that nobody recorded.
"""
from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional, Tuple

from ..model import CHECK, FAIL, NOT_MEASURED, PASS, Finding

DRILL_LOG = "exposure-window-drills.csv"
FIELDS = ("date", "kind", "system", "minutes", "result", "notes")
KINDS = ("containment", "restore")
RESULTS = ("pass", "fail")
CONTAINMENT_MAX_DAYS = 90
RESTORE_MAX_DAYS = 183
SEAL_OFF_TARGET_MINUTES = 15


@dataclass(frozen=True)
class Drill:
    when: datetime
    kind: str
    system: str
    minutes: Optional[float]
    result: str


def parse_time(value: str) -> Optional[datetime]:
    """An ISO date or date-time as an aware UTC datetime; a time with no zone is read as UTC."""
    text = value.strip()
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text[:-1] + "+00:00" if text.endswith(("Z", "z")) else text)
    except ValueError:
        return None
    return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed.astimezone(timezone.utc)


def _minutes(value: str) -> Optional[float]:
    try:
        return float(value) if value.strip() else None
    except ValueError:
        return None


def _row_to_drill(row: dict) -> Optional[Drill]:
    when = parse_time(row.get("date") or "")
    kind = (row.get("kind") or "").strip().lower()
    result = (row.get("result") or "").strip().lower()
    if when is None or kind not in KINDS or result not in RESULTS:
        return None
    return Drill(when, kind, (row.get("system") or "").strip(), _minutes(row.get("minutes") or ""), result)


def read_drills(path: Path) -> Optional[Tuple[List[Drill], int]]:
    """(drills, skipped row count), or None when there is no log."""
    if not path.is_file():
        return None
    reader = csv.DictReader(io.StringIO(path.read_text(encoding="utf-8", errors="replace")))
    parsed = [_row_to_drill(row) for row in reader]
    drills = [d for d in parsed if d is not None]
    return drills, len(parsed) - len(drills)


def _latest(drills: List[Drill], kind: str, passed_only: bool = False) -> Optional[Drill]:
    matching = [d for d in drills if d.kind == kind and (d.result == "pass" or not passed_only)]
    return max(matching, key=lambda d: d.when) if matching else None


def _containment(drills: List[Drill], now: datetime, where: str) -> Finding:
    """The latest containment drill decides: stale, failed and slow drills each need action."""
    last = _latest(drills, "containment")
    if last is None:
        return Finding("response.drill-not-recorded", NOT_MEASURED, "No containment drill in the drill log", where)
    days = (now - last.when).days
    took = f"; the seal-off took {last.minutes:g} minutes" if last.minutes is not None else ""
    evidence = f"last drill {last.when.date().isoformat()}{took}"
    if days > CONTAINMENT_MAX_DAYS:
        return Finding("response.drill-stale", CHECK, f"Last containment drill was {days} days ago", where, evidence)
    if last.result == "fail":
        return Finding("response.drill-failed", CHECK, f"The last containment drill, {days} days ago, failed", where,
                       evidence)
    if last.minutes is not None and last.minutes > SEAL_OFF_TARGET_MINUTES:
        return Finding("response.drill-slow", CHECK,
                       f"The last containment drill took {last.minutes:g} minutes; the target is under "
                       f"{SEAL_OFF_TARGET_MINUTES}", where, evidence)
    return Finding("response.drill-recent", PASS, f"Containment drill {days} days ago", where, evidence)


def _restore(drills: List[Drill], now: datetime, where: str) -> Finding:
    last = _latest(drills, "restore", passed_only=True)
    if last is None:
        return Finding("recovery.restore-not-recorded", NOT_MEASURED, "No successful restore drill in the drill log",
                       where)
    days = (now - last.when).days
    evidence = f"last successful restore {last.when.date().isoformat()}"
    if days > RESTORE_MAX_DAYS:
        return Finding("recovery.restore-drill-stale", FAIL, f"Last successful restore drill was {days} days ago",
                       where, evidence)
    return Finding("recovery.restore-drill-recent", PASS, f"Successful restore drill {days} days ago", where, evidence)


def append_drill(path: Path, drill: Drill, notes: str = "") -> None:
    """Add one drill to the log, writing the header first when the log is new.

    This is the only file the kit ever writes, and only when a person asks it to.
    """
    if drill.kind not in KINDS or drill.result not in RESULTS:
        raise ValueError(f"a drill needs a kind in {KINDS} and a result in {RESULTS}")
    new = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        if new:
            writer.writerow(FIELDS)
        minutes = "" if drill.minutes is None else f"{drill.minutes:g}"
        writer.writerow([drill.when.isoformat(timespec="minutes"), drill.kind, drill.system, minutes, drill.result,
                         notes])


def check_drills(log_path: Path, now: datetime, where: str = DRILL_LOG) -> List[Finding]:
    loaded = read_drills(log_path)
    if loaded is None:
        return [Finding("response.drill-not-recorded", NOT_MEASURED, "No drill log, so drills are not measured"),
                Finding("recovery.restore-not-recorded", NOT_MEASURED, "No drill log, so restores are not measured")]
    drills, skipped = loaded
    findings = [_containment(drills, now, where), _restore(drills, now, where)]
    if skipped:
        findings = [Finding(f.id, f.status, f.title, f.where, f"{f.evidence}; {skipped} row(s) skipped".lstrip("; "))
                    for f in findings]
    return findings
