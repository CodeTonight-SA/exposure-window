"""The `plan` command: a six-month plan in four workstreams, from the gaps a check found.

Each fail or check finding becomes an action with an owner and a "Done when"
test, in the workstream of its control. The playbook actions that no scan can
see are listed too, marked for the team to confirm. Owners are roles from
Andrew Baker's checklist; rename them to fit your organisation.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Tuple

from .controls import WORKSTREAMS, Workstream, control_for, guidance_for
from .model import ACTION_STATUSES, FAIL, STATUS_LABELS, CheckResult, Finding, place_key

MAX_PLACES = 3
OWNER_BY_CONTROL = {
    "edge": "Network or platform lead", "egress": "Network or platform lead", "patch": "Vulnerability management lead",
    "blast-radius": "Cloud and platform leads", "response": "Incident response lead", "recovery": "Backup owner",
}
OWNER_BY_FINDING = {
    "blast.secret-in-code": "Identity and cloud leads",
    "blast.host-plaintext-cloud-keys": "Identity lead",
    "response.host-no-edr": "Endpoint lead",
    "egress.host-no-sse-client": "Endpoint lead",
    "patch.host-auto-updates-off": "Endpoint lead",
    "response.no-detection-in-code": "Security operations lead",
}
WORKSTREAM_MONTHS = {"attack-surface": (1, 2), "blast-radius": (2, 4), "response-time": (1, 6), "recovery-time": (1, 6)}

# The playbook actions no scan can see: (workstream, action, owner, done when). See PLAYBOOK.md.
CONFIRM: Tuple[Tuple[str, str, str, str], ...] = (
    ("attack-surface", "Discover every internet-facing asset, continuously", "Network or platform lead",
     "One query lists every internet-facing asset with an owner, including container images, bundled runtimes "
     "and suppliers' hosted services."),
    ("attack-surface", "Pre-approve emergency patches as a standing change type", "Change manager",
     "Emergency patches ship with automated tests, a canary and automatic rollback, without a meeting."),
    ("attack-surface", "Close multi-factor authentication and legacy authentication gaps", "Identity lead",
     "The policy ran in report-only mode for a week, affected accounts were fixed, and it is enforced on all "
     "remote, admin and cloud access."),
    ("attack-surface", "Review vendor and third-party access", "Identity lead with procurement",
     "Every application permission has a named business owner, and anything unrecognised or unused is revoked."),
    ("blast-radius", "Segment networks, and prove the segmentation with a test", "Network lead",
     "A test from a compromised-laptop position shows what it could reach, repeated at least quarterly, with the "
     "reachable set shrinking each time."),
    ("blast-radius", "Separate development from production, and isolate management infrastructure", "Platform lead",
     "A developer credential cannot change production, and management systems are reachable only from a "
     "management network."),
    ("response-time", "Pre-build a seal-off at five levels, from one server to a whole business area",
     "Incident response lead",
     "Each level applies and reverses in one step, and seals off within 15 minutes of detection in a drill."),
    ("response-time", "Write down when containment runs automatically", "Security lead with business owners",
     "A written rule sets automation by detection confidence and business impact, and an on-duty engineer "
     "confirms or reverses each automatic action within minutes."),
    ("response-time", "Detect credential spraying", "Security operations lead",
     "The queries run as scheduled alerts, and a controlled test spray raises an alert that someone acts on."),
    ("recovery-time", "Make backups immutable and isolate them from production credentials", "Backup owner",
     "An administrator of your identity provider cannot delete or change the backups."),
    ("recovery-time", "Practise restoring, at realistic scale", "Backup owner with system owners",
     "Every critical system was restored at least twice in the last year, and each restore was timed."),
)


@dataclass
class Action:
    title: str
    owner: str
    done_when: str
    status: str = ""
    places: List[str] = field(default_factory=list)


@dataclass
class Stream:
    workstream: Workstream
    months: Tuple[int, int]
    from_scan: List[Action]
    to_confirm: List[Action]


def month_name(start: datetime, offset: int) -> str:
    year, month = divmod(start.month - 1 + offset, 12)
    return datetime(start.year + year, month + 1, 1).strftime("%B %Y")


def _owner(finding: Finding) -> str:
    return OWNER_BY_FINDING.get(finding.id, OWNER_BY_CONTROL[control_for(finding.id).key])


def _actions_from(findings: List[Finding]) -> List[Action]:
    """One action per finding type, failures first, with up to MAX_PLACES places listed.

    The order depends only on the findings, never on the order they arrived in.
    """
    grouped: Dict[str, List[Finding]] = {}
    for finding in sorted(findings, key=lambda f: (f.status != FAIL, f.id, place_key(f.where), f.title)):
        grouped.setdefault(finding.id, []).append(finding)
    return [Action(group[0].title if len(group) == 1 else f"{group[0].title} (and {len(group) - 1} more like it)",
                   _owner(group[0]), guidance_for(fid).done_when, group[0].status,
                   [f.where for f in group if f.where][:MAX_PLACES]) for fid, group in grouped.items()]


def build_plan(result: CheckResult) -> List[Stream]:
    actionable = [f for f in result.findings if f.status in ACTION_STATUSES]
    streams = []
    for ws in WORKSTREAMS:
        mine = [f for f in actionable if control_for(f.id).workstream == ws.key]
        confirm = [Action(title, owner, done) for key, title, owner, done in CONFIRM if key == ws.key]
        streams.append(Stream(ws, WORKSTREAM_MONTHS[ws.key], _actions_from(mine), confirm))
    return streams


# ---------------------------------------------------------------- rendering

def _span(stream: Stream, start: datetime) -> str:
    first, last = stream.months
    return f"{stream.workstream.months}: {month_name(start, first - 1)} to {month_name(start, last - 1)}"


def _action_lines(action: Action, scanned: bool) -> List[str]:
    label = f"[{STATUS_LABELS[action.status]}] " if scanned else ""
    lines = [f"  - {label}{action.title}"]
    lines += [f"    Where: {', '.join(action.places)}"] if action.places else []
    return lines + [f"    Owner: {action.owner}", f"    Done when: {action.done_when}"]


def _stream_lines(number: int, stream: Stream, start: datetime) -> List[str]:
    lines = ["", f"Workstream {number}: {stream.workstream.title} ({_span(stream, start)})"]
    lines += ["  From the scan:"] + [line for a in stream.from_scan for line in _action_lines(a, True)] \
        if stream.from_scan else ["  From the scan: nothing to fix that the scan can see."]
    lines += ["  The scan cannot see these, so confirm them:"]
    return lines + [line for a in stream.to_confirm for line in _action_lines(a, False)]


def render_plan_text(streams: List[Stream], result: CheckResult, start: datetime, version: str) -> str:
    lines = [f"exposure-window {version}: six-month plan from {month_name(start, 0)}",
             f"Built from a check of {result.target}. Owners are roles; rename them to fit your organisation.",
             "The four workstreams overlap. Response and recovery work starts in month 1."]
    lines += [line for i, s in enumerate(streams, 1) for line in _stream_lines(i, s, start)]
    return "\n".join(lines)


def _action_dict(action: Action) -> dict:
    return {"title": action.title, "owner": action.owner, "done_when": action.done_when,
            "status": action.status or "confirm", "where": action.places}


def render_plan_json(streams: List[Stream], result: CheckResult, start: datetime, version: str) -> str:
    return json.dumps({"tool": "exposure-window", "version": version, "command": "plan", "target": result.target,
                       "start": start.strftime("%Y-%m"),
                       "workstreams": [{"key": s.workstream.key, "title": s.workstream.title,
                                        "months": {"from": month_name(start, s.months[0] - 1),
                                                   "to": month_name(start, s.months[1] - 1)},
                                        "from_scan": [_action_dict(a) for a in s.from_scan],
                                        "to_confirm": [_action_dict(a) for a in s.to_confirm]} for s in streams]},
                      indent=2)


def _markdown_rows(actions: List[Action], scanned: bool) -> List[str]:
    return [f"| {STATUS_LABELS[a.status] if scanned else 'Confirm'} | {a.title.replace('|', '/')} | {a.owner} | "
            f"{a.done_when.replace('|', '/')} |" for a in actions]


def render_plan_markdown(streams: List[Stream], result: CheckResult, start: datetime, version: str) -> str:
    lines = [f"# Six-month plan from {month_name(start, 0)}", "",
             f"Built by exposure-window {version} from a check of `{result.target}`. Owners are roles; rename them.",
             ""]
    for i, stream in enumerate(streams, 1):
        lines += [f"## Workstream {i}: {stream.workstream.title}", "", f"{_span(stream, start)}.", "",
                  "| Status | Action | Owner | Done when |", "|---|---|---|---|"]
        lines += _markdown_rows(stream.from_scan, True) + _markdown_rows(stream.to_confirm, False) + [""]
    return "\n".join(lines)


PLAN_RENDERERS = {"text": render_plan_text, "json": render_plan_json, "markdown": render_plan_markdown}
