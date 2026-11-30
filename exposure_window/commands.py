"""One handler per command. Each returns the process exit code.

Exit codes: 0 when nothing needs action, 1 when a `check` or `edge` finding does,
and 2 for a usage error. `window`, `scorecard`, `plan` and `drill` report and
exit 0 unless their input is unusable.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from . import __version__
from .checks import run_check
from .checks.drills import DRILL_LOG, Drill, append_drill, check_drills, read_drills
from .edge import EdgeUsageError, run_edge
from .github_source import load_github
from .model import CheckResult
from .times import parse_time
from .plan import PLAN_RENDERERS, build_plan
from .report import RENDERERS, render_text, result_from_json
from .scorecard import SCORECARD_RENDERERS, build_scorecard, load_answers, template
from .window import WINDOW_RENDERERS, WindowInputError, build_report, load_exposures

USAGE_ERROR = 2


def now_utc() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


def usage_error(message: str) -> int:
    print(f"exposure-window: {message}", file=sys.stderr)
    return USAGE_ERROR


def _finish(result: CheckResult, fmt: str, report_only: bool) -> int:
    print(RENDERERS[fmt](result, __version__))
    return 0 if report_only or not result.needs_action() else 1


def cmd_check(args: argparse.Namespace) -> int:
    target = Path(args.path)
    if not target.is_dir():
        return usage_error(f"{args.path} is not a folder")
    drills = Path(args.drills) if args.drills else None
    result = run_check(target, now=now_utc(), include_host=not args.no_host, drills_path=drills, label=args.path)
    return _finish(result, args.format, args.report_only)


def cmd_edge(args: argparse.Namespace) -> int:
    try:
        findings = run_edge(args.hosts, args.origin)
    except EdgeUsageError as exc:
        return usage_error(str(exc))
    result = CheckResult(f"edge for {', '.join(args.hosts)}", now_utc(), findings, scope=("edge",))
    return _finish(result, args.format, args.report_only)


def cmd_window(args: argparse.Namespace) -> int:
    now = now_utc()
    try:
        if args.github:
            exposures, notes = load_github(args.github)
            source = f"GitHub alerts for {args.github}"
        else:
            exposures, notes, source = load_exposures(Path(args.file)), [], args.file
    except (WindowInputError, ValueError) as exc:
        return usage_error(str(exc))
    print(WINDOW_RENDERERS[args.format](build_report(exposures, now, source, notes), __version__))
    return 0


def _default_drill_log(given: Optional[str]) -> Optional[Path]:
    if given:
        return Path(given)
    local = Path(DRILL_LOG)
    return local if local.is_file() else None


def cmd_scorecard(args: argparse.Namespace) -> int:
    if args.template:
        print(json.dumps(template(), indent=2))
        return 0
    try:
        answers = load_answers(Path(args.answers) if args.answers else None)
    except (OSError, ValueError) as exc:
        return usage_error(f"the answers file could not be read: {exc}")
    now = now_utc()
    rows = build_scorecard(answers, _default_drill_log(args.drills), now)
    print(SCORECARD_RENDERERS[args.format](rows, __version__, now))
    return 0


def _plan_start(text: Optional[str]) -> Optional[datetime]:
    if not text:
        now = now_utc()
        return datetime(now.year, now.month, 1, tzinfo=timezone.utc)
    try:
        return datetime.strptime(text, "%Y-%m").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _plan_source(args: argparse.Namespace) -> CheckResult:
    if args.from_file:
        return result_from_json(json.loads(Path(args.from_file).read_text(encoding="utf-8")))
    target = Path(args.path)
    if not target.is_dir():
        raise ValueError(f"{args.path} is not a folder")
    return run_check(target, now=now_utc(), include_host=not args.no_host, label=args.path)


def cmd_plan(args: argparse.Namespace) -> int:
    start = _plan_start(args.start)
    if start is None:
        return usage_error("--start must look like 2027-01")
    try:
        result = _plan_source(args)
    except (OSError, ValueError, KeyError) as exc:
        return usage_error(f"could not build the plan: {exc}")
    print(PLAN_RENDERERS[args.format](build_plan(result), result, start, __version__))
    return 0


def cmd_drill_add(args: argparse.Namespace) -> int:
    when = parse_time(args.date) if args.date else now_utc()
    if when is None:
        return usage_error("--date must be an ISO date such as 2026-11-30")
    drill = Drill(when, args.kind, args.system.strip(), args.minutes, args.result)
    append_drill(Path(args.log), drill, args.notes or "")
    print(f"Recorded a {drill.kind} drill of {drill.system} on {when.date().isoformat()} ({drill.result}) in {args.log}.")
    return 0


def cmd_drill_list(args: argparse.Namespace) -> int:
    log = Path(args.log)
    loaded = read_drills(log)
    if loaded is None:
        print(f"No drill log at {args.log}. Record one with `exposure-window drill add`.")
        return 0
    drills, skipped = loaded
    now = now_utc()
    lines = [f"{d.when.date().isoformat()}  {d.kind:<11}  {d.result:<4}  "
             f"{'' if d.minutes is None else f'{d.minutes:g} min':<8}  {d.system}"
             for d in sorted(drills, key=lambda d: d.when, reverse=True)]
    print("\n".join(lines + ([f"{skipped} row(s) could not be read and were skipped."] if skipped else [])))
    print(render_text(CheckResult(args.log, now, check_drills(log, now, where=args.log),
                                  scope=("response", "recovery")), __version__))
    return 0
