"""The `scorecard` command: Andrew Baker's nine monthly measures, with his suggested targets.

Values come from an answers file (self-reported) and, where it holds them, from
the drill log (measured). A measure with no value prints "not measured": the
scorecard never estimates. He calls these targets suggestions rather than an
industry standard (see docs/measures.md).
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from .checks.drills import CONTAINMENT_MAX_DAYS, Drill, read_drills
from .times import parse_time

MEETS, MISSES, NOT_MEASURED = "meets", "misses", "not measured"
SELF_REPORTED, DRILL_LOG = "self-reported", "drill log"
UNKNOWN = ("", "unknown", "don't know", "dont know", "not sure", "n/a")
# Set from the drill log when the latest recent containment drill failed. Not an answers-file key.
DRILL_FAILED = "_seal_off_drill_failed"
DRILL_ONLY_KEYS = {8: (DRILL_FAILED,)}


@dataclass(frozen=True)
class Measure:
    number: int
    title: str
    tells: str
    target: str
    keys: Tuple[str, ...]


@dataclass(frozen=True)
class Row:
    measure: Measure
    value: str
    status: str
    source: str


MEASURES: Tuple[Measure, ...] = (
    Measure(1, "Time to identify exposure", "Hours from a critical advisory to knowing every affected system",
            "Under 4 hours", ("time_to_identify_exposure_hours",)),
    Measure(2, "Time to verified containment, exploited internet-facing vulnerabilities",
            "Hours from advisory to a tested compensating control or patch", "Under 24 hours",
            ("time_to_verified_containment_hours",)),
    Measure(3, "Time to permanent remediation, exploited internet-facing vulnerabilities",
            "Hours from advisory to the fix deployed everywhere", "Under 72 hours",
            ("time_to_permanent_remediation_hours",)),
    Measure(4, "Origins and admin interfaces reachable from the public internet, other than through an "
            "identity-aware gateway", "Whether isolation is real", "Zero", ("publicly_reachable_origins_and_admin",)),
    Measure(5, "EDR coverage of servers and laptops", "Whether you would see an attacker on a managed device",
            "100% of managed devices, in prevention mode", ("edr_coverage_percent", "edr_prevention_mode")),
    Measure(6, "Users on phishing-resistant MFA", "How exposed you are to credential theft and reuse", "All users",
            ("phishing_resistant_mfa_percent",)),
    Measure(7, "Tested lateral movement reachability", "How far a compromised laptop can actually get, measured by "
            "testing", "Tested at least quarterly, shrinking each time",
            ("lateral_movement_last_tested", "lateral_movement_shrinking")),
    Measure(8, "Time from detection to seal-off", "Whether an intruder stays in the area they entered",
            "Under 15 minutes, proven in drills", ("seal_off_minutes",)),
    Measure(9, "Restore tests completed", "Whether recovery works", "Every critical system, at least twice a year",
            ("critical_systems", "critical_systems_restored_twice_last_year")),
)


def template() -> dict:
    """An answers file with every key empty, for a person or an AI skill to fill in."""
    answers: Dict[str, object] = {key: None for m in MEASURES for key in m.keys}
    answers["_notes"] = ("Leave a value null when you do not know it; the scorecard prints 'not measured'. Hours and "
                         "minutes are numbers, percentages are 0-100, dates are YYYY-MM-DD, yes or no is true or false.")
    return answers


def _number(answers: dict, key: str) -> Optional[float]:
    value = answers.get(key)
    if isinstance(value, bool) or value is None or (isinstance(value, str) and value.strip().lower() in UNKNOWN):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _flag(answers: dict, key: str) -> Optional[bool]:
    value = answers.get(key)
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower() if value is not None else ""
    return {"yes": True, "true": True, "no": False, "false": False}.get(text)


def _below(value: Optional[float], limit: float, unit: str) -> Optional[Tuple[str, bool]]:
    return None if value is None else (f"{value:g} {unit}", value < limit)


def _edr(answers: dict, _: datetime) -> Optional[Tuple[str, bool]]:
    coverage, prevention = _number(answers, "edr_coverage_percent"), _flag(answers, "edr_prevention_mode")
    if coverage is None or (coverage >= 100 and prevention is None):
        return None
    mode = {True: "prevention mode", False: "detection only", None: "mode unknown"}[prevention]
    return f"{coverage:g}%, {mode}", coverage >= 100 and prevention is True


def _lateral(answers: dict, now: datetime) -> Optional[Tuple[str, bool]]:
    tested = parse_time(str(answers.get("lateral_movement_last_tested") or ""))
    if tested is None:
        never = str(answers.get("lateral_movement_last_tested") or "").strip().lower() == "never"
        return ("never tested", False) if never else None
    days = (now - tested).days
    shrinking = _flag(answers, "lateral_movement_shrinking")
    note = {True: "shrinking", False: "not shrinking", None: "trend unknown"}[shrinking]
    return f"tested {days} days ago, {note}", days <= 92 and shrinking is True


def _restores(answers: dict, _: datetime) -> Optional[Tuple[str, bool]]:
    total, done = _number(answers, "critical_systems"), _number(answers, "critical_systems_restored_twice_last_year")
    if total is None or done is None:
        return None
    return f"{done:g} of {total:g} critical systems", total > 0 and done >= total


def _seal_off(answers: dict, _: datetime) -> Optional[Tuple[str, bool]]:
    if answers.get(DRILL_FAILED):
        return "the last drill failed", False
    return _below(_number(answers, "seal_off_minutes"), 15, "minutes")


def _mfa(answers: dict, _: datetime) -> Optional[Tuple[str, bool]]:
    percent = _number(answers, "phishing_resistant_mfa_percent")
    return None if percent is None else (f"{percent:g}% of users", percent >= 100)


EVALUATORS: Dict[int, Callable[[dict, datetime], Optional[Tuple[str, bool]]]] = {
    1: lambda a, _: _below(_number(a, "time_to_identify_exposure_hours"), 4, "hours"),
    2: lambda a, _: _below(_number(a, "time_to_verified_containment_hours"), 24, "hours"),
    3: lambda a, _: _below(_number(a, "time_to_permanent_remediation_hours"), 72, "hours"),
    4: lambda a, _: _below(_number(a, "publicly_reachable_origins_and_admin"), 1, "reachable"),
    5: _edr,
    6: _mfa,
    7: _lateral,
    8: _seal_off,
    9: _restores,
}


def _latest_recent_containment(drills: List[Drill], now: datetime) -> Optional[Drill]:
    recent = [d for d in drills if d.kind == "containment" and (now - d.when).days <= CONTAINMENT_MAX_DAYS]
    return max(recent, key=lambda d: d.when) if recent else None


def _from_drills(drills: List[Drill], now: datetime) -> dict:
    """Measured values the drill log can supply, judged the same way `check` judges the log.

    Only the latest containment drill of the last 90 days counts: if it failed, the
    seal-off misses its target whatever the answers say; if it passed, its time is
    the measured value. Restores count when they passed within the last year.
    """
    measured: Dict[str, object] = {}
    latest = _latest_recent_containment(drills, now)
    if latest is not None and latest.result == "fail":
        measured[DRILL_FAILED] = True
    elif latest is not None and latest.minutes is not None:
        measured["seal_off_minutes"] = latest.minutes
    year_ago = now - timedelta(days=365)
    restores = [d.system for d in drills if d.kind == "restore" and d.result == "pass" and d.when >= year_ago]
    twice = {system for system in restores if restores.count(system) >= 2}
    if restores:
        measured["critical_systems_restored_twice_last_year"] = float(len(twice))
    return measured


def build_scorecard(answers: dict, drills_path: Optional[Path], now: datetime) -> List[Row]:
    loaded = read_drills(drills_path) if drills_path else None
    measured = _from_drills(loaded[0], now) if loaded else {}
    merged = {**answers, **measured}
    rows = []
    for measure in MEASURES:
        outcome = EVALUATORS[measure.number](merged, now)
        keys = measure.keys + DRILL_ONLY_KEYS.get(measure.number, ())
        source = DRILL_LOG if any(k in measured for k in keys) else SELF_REPORTED
        rows.append(Row(measure, outcome[0], MEETS if outcome[1] else MISSES, source) if outcome
                    else Row(measure, "not measured", NOT_MEASURED, ""))
    return rows


def load_answers(path: Optional[Path]) -> dict:
    if path is None:
        return {}
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError("the answers file must hold a JSON object")
    return data


# ---------------------------------------------------------------- rendering

def render_scorecard_text(rows: List[Row], version: str, now: datetime) -> str:
    lines = [f"exposure-window {version}: monthly scorecard, {now.strftime('%Y-%m-%d %H:%M UTC')}", ""]
    for row in rows:
        source = f" ({row.source})" if row.source else ""
        lines += [f"{row.measure.number}. {row.measure.title}",
                  f"   Value: {row.value}{source}    Target: {row.measure.target}    Status: {row.status.upper()}"]
    counts = {status: sum(1 for r in rows if r.status == status) for status in (MEETS, MISSES, NOT_MEASURED)}
    lines += ["", f"Summary: {counts[MEETS]} meet the target, {counts[MISSES]} miss it, {counts[NOT_MEASURED]} not measured.",
              "The targets are Andrew Baker's suggestions, not an industry standard. Measure the real figure first."]
    return "\n".join(lines)


def render_scorecard_json(rows: List[Row], version: str, now: datetime) -> str:
    return json.dumps({"tool": "exposure-window", "version": version, "command": "scorecard",
                       "generated_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                       "measures": [{"number": r.measure.number, "title": r.measure.title, "tells": r.measure.tells,
                                     "target": r.measure.target, "value": r.value, "status": r.status,
                                     "source": r.source} for r in rows]}, indent=2)


def render_scorecard_markdown(rows: List[Row], version: str, now: datetime) -> str:
    lines = ["# Monthly scorecard", "", f"Generated {now.strftime('%Y-%m-%d %H:%M UTC')} by exposure-window {version}.",
             "", "| # | Measure | Value | Target | Status |", "|---|---|---|---|---|"]
    lines += [f"| {r.measure.number} | {r.measure.title} | {r.value}{f' ({r.source})' if r.source else ''} | "
              f"{r.measure.target} | {r.status} |" for r in rows]
    lines += ["", "The targets are Andrew Baker's suggestions, not an industry standard."]
    return "\n".join(lines)


SCORECARD_RENDERERS = {"text": render_scorecard_text, "json": render_scorecard_json,
                       "markdown": render_scorecard_markdown}
