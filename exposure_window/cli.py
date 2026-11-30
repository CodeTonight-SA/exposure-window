"""The `exposure-window` command line: the parser, and dispatch to exposure_window.commands.

Exit codes: 0 when nothing needs action, 1 when a `check` or `edge` finding
needs action (a fail or a check), and 2 for a usage error. `--report-only`
always exits 0 on a finished run, so the command can sit in CI before anyone is
ready to enforce it.
"""
from __future__ import annotations

import argparse
import sys
from typing import List, Optional

from . import __version__, commands
from .checks.drills import DRILL_LOG, KINDS, RESULTS

FORMATS = ("text", "json", "markdown")


def _add_check(sub: argparse._SubParsersAction) -> None:
    check = sub.add_parser("check", help="check a repository and this machine against the six controls")
    check.add_argument("path", nargs="?", default=".", help="the folder to check (default: the current folder)")
    check.add_argument("--format", choices=FORMATS + ("sarif",), default="text",
                       help="output format; sarif is for GitHub code scanning (default: text)")
    check.add_argument("--no-host", action="store_true", help="skip the checks on this machine, for example in CI")
    check.add_argument("--report-only", action="store_true", help="always exit 0 on a finished run")
    check.add_argument("--drills", metavar="FILE", help=f"the drill log to read (default: {DRILL_LOG} in the folder)")
    check.set_defaults(handler=commands.cmd_check)


def _add_edge(sub: argparse._SubParsersAction) -> None:
    edge = sub.add_parser("edge", help="is each host behind an edge, and does its origin answer directly?",
                          description="Makes only the requests a web browser makes, to hosts you name. "
                                      "Name only hosts you run or have permission to test.")
    edge.add_argument("hosts", nargs="+", metavar="HOST", help="host names, such as www.example.com (at most 20)")
    edge.add_argument("--origin", metavar="IP", help="the origin's IP address, to test whether it answers directly "
                                                     "(needs exactly one host)")
    edge.add_argument("--format", choices=FORMATS, default="text", help="output format (default: text)")
    edge.add_argument("--report-only", action="store_true", help="always exit 0 on a finished run")
    edge.set_defaults(handler=commands.cmd_edge)


def _add_window(sub: argparse._SubParsersAction) -> None:
    window = sub.add_parser("window", help="the exposure-window distribution: median, 95th percentile, maximum")
    source = window.add_mutually_exclusive_group(required=True)
    source.add_argument("file", nargs="?", help="a CSV or JSON exposure log (id, kind, exploitable_at, neutralised_at)")
    source.add_argument("--github", metavar="OWNER/REPO", help="read the repository's security alerts through gh")
    window.add_argument("--format", choices=FORMATS, default="text", help="output format (default: text)")
    window.set_defaults(handler=commands.cmd_window)


def _add_scorecard(sub: argparse._SubParsersAction) -> None:
    card = sub.add_parser("scorecard", help="the nine monthly measures, with 'not measured' where unknown")
    card.add_argument("--answers", metavar="FILE", help="a JSON answers file (see --template)")
    card.add_argument("--drills", metavar="FILE",
                      help=f"the drill log to read (default: {DRILL_LOG} in the current folder, if present)")
    card.add_argument("--template", action="store_true", help="print an empty answers file and exit")
    card.add_argument("--format", choices=FORMATS, default="text", help="output format (default: text)")
    card.set_defaults(handler=commands.cmd_scorecard)


def _add_plan(sub: argparse._SubParsersAction) -> None:
    plan = sub.add_parser("plan", help="a six-month plan in four workstreams, from the gaps a check finds")
    plan.add_argument("path", nargs="?", default=".", help="the folder to check (default: the current folder)")
    plan.add_argument("--from", dest="from_file", metavar="FILE", help="build from saved `check --format json` output")
    plan.add_argument("--start", metavar="YYYY-MM", help="the plan's first month (default: this month)")
    plan.add_argument("--no-host", action="store_true", help="leave this machine out of the plan")
    plan.add_argument("--format", choices=FORMATS, default="text", help="output format (default: text)")
    plan.set_defaults(handler=commands.cmd_plan)


def _add_drill(sub: argparse._SubParsersAction) -> None:
    drill = sub.add_parser("drill", help="record and list containment and restore drills")
    actions = drill.add_subparsers(dest="action", metavar="ACTION")
    actions.required = True
    add = actions.add_parser("add", help="record one drill (the only command that writes a file)")
    add.add_argument("--kind", choices=KINDS, required=True)
    add.add_argument("--system", required=True, help="what was sealed off or restored")
    add.add_argument("--result", choices=RESULTS, default="pass")
    add.add_argument("--minutes", type=float, help="how long the seal-off or restore took")
    add.add_argument("--date", help="when it happened, as an ISO date or date-time (default: now)")
    add.add_argument("--notes", help="a short note")
    add.add_argument("--log", default=DRILL_LOG, help=f"the drill log (default: {DRILL_LOG})")
    add.set_defaults(handler=commands.cmd_drill_add)
    show = actions.add_parser("list", help="list recorded drills and what they mean for the checks")
    show.add_argument("--log", default=DRILL_LOG, help=f"the drill log (default: {DRILL_LOG})")
    show.set_defaults(handler=commands.cmd_drill_list)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="exposure-window",
        description="Read-only checks, a scorecard and a six-month plan built on Andrew Baker's defence advice. "
                    "Nothing is changed. Andrew Baker and Capitec have not reviewed or endorsed this kit.")
    parser.add_argument("--version", action="version", version=f"exposure-window {__version__}")
    sub = parser.add_subparsers(dest="command", metavar="COMMAND")
    sub.required = True
    for add in (_add_check, _add_edge, _add_window, _add_scorecard, _add_plan, _add_drill):
        add(sub)
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    args = build_parser().parse_args(argv)
    return args.handler(args)
