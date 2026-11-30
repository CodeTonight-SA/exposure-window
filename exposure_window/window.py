"""The `window` command: the exposure-window distribution from a log of exposures.

The rules are the ones docs/measures.md states, so a reader can repeat the
arithmetic:

1. Times without a zone are UTC; a date with no time is midnight UTC.
2. The length of an exposure is neutralised_at minus exploitable_at.
3. An exposure that is still open counts at its current age, as a lower bound.
4. An exposure with no exploitable_at is counted, but left out of the arithmetic.
5. The median is the middle length, or the mean of the two middle lengths.
6. The 95th percentile is the length at position ceil(0.95 x n), counting from 1.
7. The maximum is the longest length.
"""
from __future__ import annotations

import csv
import io
import json
import math
import statistics
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

from .times import parse_time

COLUMNS = ("id", "kind", "exploitable_at", "neutralised_at")


class WindowInputError(ValueError):
    """An exposure log the command cannot read."""


@dataclass(frozen=True)
class Exposure:
    id: str
    kind: str
    start: Optional[datetime]
    end: Optional[datetime]


@dataclass
class Stats:
    count: int
    open: int
    unknown_start: int
    median_hours: Optional[float]
    p95_hours: Optional[float]
    max_hours: Optional[float]
    max_is_open: bool


@dataclass
class WindowReport:
    source: str
    generated_at: datetime
    overall: Stats
    by_kind: Dict[str, Stats] = field(default_factory=dict)
    notes: List[str] = field(default_factory=list)


def _record(item: dict) -> Exposure:
    start_text, end_text = str(item.get("exploitable_at") or ""), str(item.get("neutralised_at") or "")
    start, end = parse_time(start_text), parse_time(end_text)
    if (start_text.strip() and start is None) or (end_text.strip() and end is None):
        raise WindowInputError(f"exposure {item.get('id')!r} has a time that is not an ISO date")
    if start and end and end < start:
        raise WindowInputError(f"exposure {item.get('id')!r} was neutralised before it became exploitable")
    return Exposure(str(item.get("id") or ""), str(item.get("kind") or "unspecified").strip() or "unspecified",
                    start, end)


def _rows(text: str, suffix: str) -> List[dict]:
    if suffix == ".json" or text.lstrip().startswith(("[", "{")):
        data = json.loads(text)
        return data.get("exposures", []) if isinstance(data, dict) else data
    reader = csv.DictReader(io.StringIO(text))
    missing = {"id", "exploitable_at", "neutralised_at"} - set(reader.fieldnames or [])
    if missing:
        raise WindowInputError(f"the CSV header lacks {', '.join(sorted(missing))}")
    return list(reader)


def load_exposures(path: Path) -> List[Exposure]:
    """Exposures from a CSV or JSON file with the columns id, kind, exploitable_at, neutralised_at."""
    try:
        text = path.read_text(encoding="utf-8-sig")
        return [_record(item) for item in _rows(text, path.suffix.lower())]
    except (OSError, ValueError, AttributeError, TypeError) as exc:
        raise WindowInputError(f"{path} could not be read as an exposure log: {exc}") from None


def nearest_rank(values: List[float], percentile: float) -> float:
    """The nearest-rank percentile: the value at position ceil(p x n) of the sorted values, counting from 1."""
    ordered = sorted(values)
    return ordered[max(1, math.ceil(percentile * len(ordered))) - 1]


def _hours(exposure: Exposure, now: datetime) -> float:
    return ((exposure.end or now) - exposure.start).total_seconds() / 3600


def stats(exposures: List[Exposure], now: datetime) -> Stats:
    known = [e for e in exposures if e.start is not None]
    lengths = [(_hours(e, now), e.end is None) for e in known]
    values = [hours for hours, _ in lengths]
    longest = max(lengths, default=(None, False))
    return Stats(count=len(exposures), open=sum(1 for e in exposures if e.end is None),
                 unknown_start=len(exposures) - len(known),
                 median_hours=statistics.median(values) if values else None,
                 p95_hours=nearest_rank(values, 0.95) if values else None,
                 max_hours=longest[0], max_is_open=longest[1])


def build_report(exposures: List[Exposure], now: datetime, source: str, notes: Optional[List[str]] = None) -> WindowReport:
    kinds = sorted({e.kind for e in exposures})
    by_kind = {kind: stats([e for e in exposures if e.kind == kind], now) for kind in kinds}
    return WindowReport(source, now, stats(exposures, now), by_kind if len(kinds) > 1 else {}, list(notes or []))


# ---------------------------------------------------------------- rendering

def human(hours: Optional[float]) -> str:
    if hours is None:
        return "not measured"
    if hours < 1:
        return f"{round(hours * 60)} min"
    if hours < 48:
        return f"{hours:.1f} h"
    return f"{hours / 24:.1f} days"


def _stats_lines(name: str, s: Stats) -> List[str]:
    largest = human(s.max_hours) + (" (still open, so at least this long)" if s.max_is_open else "")
    return [f"{name}: {s.count} exposure(s), {s.open} still open, {s.unknown_start} with an unknown start",
            f"  median {human(s.median_hours)}, 95th percentile {human(s.p95_hours)}, maximum {largest}"]


def render_window_text(report: WindowReport, version: str) -> str:
    lines = [f"exposure-window {version}: exposure window from {report.source}, "
             f"{report.generated_at.strftime('%Y-%m-%d %H:%M UTC')}", ""]
    lines += _stats_lines("All exposures", report.overall)
    lines += [line for kind, s in report.by_kind.items() for line in [""] + _stats_lines(kind, s)]
    lines += [""] + [f"Not measured: {note}" for note in report.notes] if report.notes else []
    lines += ["", "Open exposures count at their current age, so the median, 95th percentile and maximum are "
                  "lower bounds while anything is open. The rules are in docs/measures.md."]
    return "\n".join(lines)


def _stats_dict(s: Stats) -> dict:
    return {"count": s.count, "open": s.open, "unknown_start": s.unknown_start, "median_hours": s.median_hours,
            "p95_hours": s.p95_hours, "max_hours": s.max_hours, "max_is_open": s.max_is_open}


def render_window_json(report: WindowReport, version: str) -> str:
    return json.dumps({"tool": "exposure-window", "version": version, "command": "window", "source": report.source,
                       "generated_at": report.generated_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
                       "overall": _stats_dict(report.overall),
                       "by_kind": {k: _stats_dict(s) for k, s in report.by_kind.items()},
                       "not_measured": report.notes}, indent=2)


def render_window_markdown(report: WindowReport, version: str) -> str:
    rows = [("All exposures", report.overall)] + list(report.by_kind.items())
    lines = [f"# Exposure window from {report.source}", "",
             f"Generated {report.generated_at.strftime('%Y-%m-%d %H:%M UTC')} by exposure-window {version}.", "",
             "| Exposures | Count | Still open | Unknown start | Median | 95th percentile | Maximum |",
             "|---|---|---|---|---|---|---|"]
    lines += [f"| {name} | {s.count} | {s.open} | {s.unknown_start} | {human(s.median_hours)} | {human(s.p95_hours)} | "
              f"{human(s.max_hours)}{' (open)' if s.max_is_open else ''} |" for name, s in rows]
    lines += [""] + [f"- Not measured: {note}" for note in report.notes] if report.notes else []
    return "\n".join(lines)


WINDOW_RENDERERS = {"text": render_window_text, "json": render_window_json, "markdown": render_window_markdown}
