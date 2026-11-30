"""Render a check result as text, JSON or Markdown.

Every format carries the same facts: each finding with its control, status,
place, title and evidence, plus the guidance (why it matters, when it is done,
and the next step) from exposure_window.controls.
"""
from __future__ import annotations

import json
import textwrap
from typing import Callable, Dict, List

from .controls import CONTROLS, Control, control_for, guidance_for
from .model import (ACTION_STATUSES, CHECK, FAIL, NOT_MEASURED, PASS, STATUS_LABELS, STATUSES, CheckResult,
                    Finding)

SCHEMA_VERSION = 1
PASS_NOTE = ('A pass means the scan found what the control needs. The "Done when" test in PLAYBOOK.md is the '
             "proof that it works.")
_ORDER = {status: i for i, status in enumerate(STATUSES)}


def _stamp(result: CheckResult) -> str:
    return result.generated_at.strftime("%Y-%m-%d %H:%M UTC")


def by_control(findings: List[Finding]) -> Dict[str, List[Finding]]:
    """Findings grouped by control key, most urgent first within each control."""
    groups: Dict[str, List[Finding]] = {c.key: [] for c in CONTROLS}
    for finding in sorted(findings, key=lambda f: (_ORDER[f.status], f.where, f.title)):
        groups[control_for(finding.id).key].append(finding)
    return groups


def summary(result: CheckResult) -> Dict[str, int]:
    return {status: result.count(status) for status in (FAIL, CHECK, PASS, NOT_MEASURED)}


def summary_line(result: CheckResult) -> str:
    counts = summary(result)
    return (f"{counts[FAIL]} fail, {counts[CHECK]} check, {counts[PASS]} pass, "
            f"{counts[NOT_MEASURED]} not measured.")


def finding_dict(finding: Finding) -> dict:
    guide = guidance_for(finding.id)
    control = control_for(finding.id)
    return {
        "id": finding.id, "control": control.key, "control_number": control.number, "status": finding.status,
        "title": finding.title, "where": finding.where, "evidence": finding.evidence,
        "why": guide.why, "done_when": guide.done_when, "next_step": guide.next_step,
    }


# ---------------------------------------------------------------- text

def _wrap(label: str, text: str) -> str:
    return textwrap.fill(f"{label}{text}", width=100, initial_indent=" " * 10, subsequent_indent=" " * 12)


def _text_finding(finding: Finding) -> List[str]:
    head = f"  [{STATUS_LABELS[finding.status]}] {finding.title}"
    lines = [head] + ([f"          At: {finding.where}"] if finding.where else [])
    lines += [f"          Evidence: {finding.evidence}"] if finding.evidence else []
    if finding.status in ACTION_STATUSES:
        guide = guidance_for(finding.id)
        lines += [_wrap("Why: ", guide.why), _wrap("Done when: ", guide.done_when), _wrap("Next: ", guide.next_step)]
    elif finding.status == NOT_MEASURED:
        lines.append(_wrap("Next: ", guidance_for(finding.id).next_step))
    return lines


def _text_control(control: Control, findings: List[Finding]) -> List[str]:
    lines = ["", f"{control.number}. {control.title}"]
    if not findings:
        return lines + ["  No findings from this scan."]
    return lines + [line for finding in findings for line in _text_finding(finding)]


def render_text(result: CheckResult, version: str) -> str:
    groups = by_control(result.findings)
    lines = [f"exposure-window {version}: check of {result.target}, {_stamp(result)}",
             "Read-only: nothing was changed."]
    lines += [line for control in CONTROLS for line in _text_control(control, groups[control.key])]
    lines += ["", f"Summary: {summary_line(result)}", PASS_NOTE]
    return "\n".join(lines)


# ---------------------------------------------------------------- JSON

def render_json(result: CheckResult, version: str) -> str:
    payload = {
        "tool": "exposure-window", "version": version, "schema": SCHEMA_VERSION, "command": "check",
        "target": result.target, "generated_at": result.generated_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "summary": summary(result), "needs_action": result.needs_action(),
        "findings": [finding_dict(f) for control in by_control(result.findings).values() for f in control],
    }
    return json.dumps(payload, indent=2, ensure_ascii=False)


# ---------------------------------------------------------------- Markdown

def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def _markdown_control(control: Control, findings: List[Finding]) -> List[str]:
    lines = ["", f"## {control.number}. {control.title}", ""]
    if not findings:
        return lines + ["No findings from this scan."]
    lines += ["| Status | Where | Finding | Next step |", "|---|---|---|---|"]
    lines += [f"| {STATUS_LABELS[f.status]} | {_cell(f'`{f.where}`' if f.where else '')} | {_cell(f.title)} | "
              f"{_cell(guidance_for(f.id).next_step)} |" for f in findings]
    return lines


def render_markdown(result: CheckResult, version: str) -> str:
    counts = summary(result)
    lines = [f"# exposure-window check of `{result.target}`", "",
             f"Generated {_stamp(result)} by exposure-window {version}. Read-only: nothing was changed.", "",
             "| Fail | Check | Pass | Not measured |", "|---|---|---|---|",
             f"| {counts[FAIL]} | {counts[CHECK]} | {counts[PASS]} | {counts[NOT_MEASURED]} |"]
    groups = by_control(result.findings)
    lines += [line for control in CONTROLS for line in _markdown_control(control, groups[control.key])]
    lines += ["", PASS_NOTE]
    return "\n".join(lines)


RENDERERS: Dict[str, Callable[[CheckResult, str], str]] = {
    "text": render_text, "json": render_json, "markdown": render_markdown,
}
