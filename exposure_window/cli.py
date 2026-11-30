"""The `exposure-window` command line.

Exit codes: 0 when nothing needs action, 1 when a finding needs action (a fail
or a check), and 2 for a usage error. `--report-only` always exits 0 on a
finished run, so the command can sit in CI before anyone is ready to enforce it.
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from . import __version__
from .checks import run_check
from .report import RENDERERS

USAGE_ERROR = 2


def cmd_check(args: argparse.Namespace) -> int:
    target = Path(args.path)
    if not target.is_dir():
        print(f"exposure-window: {args.path} is not a folder", file=sys.stderr)
        return USAGE_ERROR
    drills = Path(args.drills) if args.drills else None
    result = run_check(target, now=datetime.now(timezone.utc), include_host=not args.no_host,
                       drills_path=drills, label=args.path)
    print(RENDERERS[args.format](result, __version__))
    if args.report_only:
        return 0
    return 1 if result.needs_action() else 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="exposure-window",
        description="Read-only checks against Andrew Baker's six defence controls. Nothing is changed.")
    parser.add_argument("--version", action="version", version=f"exposure-window {__version__}")
    commands = parser.add_subparsers(dest="command", metavar="COMMAND")
    commands.required = True

    check = commands.add_parser("check", help="check a repository and this machine against the six controls")
    check.add_argument("path", nargs="?", default=".", help="the folder to check (default: the current folder)")
    check.add_argument("--format", choices=sorted(RENDERERS), default="text", help="output format (default: text)")
    check.add_argument("--no-host", action="store_true", help="skip the checks on this machine, for example in CI")
    check.add_argument("--report-only", action="store_true", help="always exit 0 on a finished run")
    check.add_argument("--drills", metavar="FILE",
                       help="the drill log to read (default: exposure-window-drills.csv in the folder)")
    check.set_defaults(handler=cmd_check)
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    args = build_parser().parse_args(argv)
    return args.handler(args)
