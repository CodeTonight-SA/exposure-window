"""Render a check result as text, JSON, Markdown or SARIF.

Every format carries the same facts: each finding with its control, status,
place, title and evidence, plus the guidance (why it matters, when it is done,
and the next step) from exposure_window.controls. SARIF, the format GitHub
code scanning reads, carries only the findings that need action and have a
file to point at.
"""
from __future__ import annotations

import hashlib
import json
import textwrap
from datetime import datetime, timezone
from typing import Callable, Dict, List, Optional

from .checks.host import THIS_MACHINE
from .controls import CONTROLS, GUIDANCE, Control, control_for, guidance_for
from .model import (ACTION_STATUSES, CHECK, FAIL, NOT_MEASURED, PASS, STATUS_LABELS, STATUSES, CheckResult,
                    Finding, place_key)

SCHEMA_VERSION = 1
PASS_NOTE = ('A pass means the scan found what the control needs. The "Done when" test in PLAYBOOK.md is the '
             "proof that it works.")
SARIF_SCHEMA = "https://json.schemastore.org/sarif-2.1.0.json"
INFO_URI = "https://github.com/CodeTonight-SA/exposure-window"
SARIF_LEVELS = {FAIL: "error", CHECK: "warning"}
_ORDER = {status: i for i, status in enumerate(STATUSES)}


def _stamp(result: CheckResult) -> str:
    return result.generated_at.strftime("%Y-%m-%d %H:%M UTC")


def controls_in(result: CheckResult) -> List[Control]:
    return [c for c in CONTROLS if not result.scope or c.key in result.scope]


def by_control(findings: List[Finding]) -> Dict[str, List[Finding]]:
    """Findings grouped by control key, most urgent first within each control."""
    groups: Dict[str, List[Finding]] = {c.key: [] for c in CONTROLS}
    for finding in sorted(findings, key=lambda f: (_ORDER[f.status], place_key(f.where), f.title)):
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


def result_from_json(payload: dict) -> CheckResult:
    """A check result read back from `check --format json` output. Unknown finding ids are refused."""
    findings = [Finding(f["id"], f["status"], f["title"], f.get("where", ""), f.get("evidence", ""))
                for f in payload["findings"]]
    unknown = sorted({f.id for f in findings} - set(GUIDANCE))
    if unknown:
        raise ValueError(f"unknown finding ids: {', '.join(unknown)}")
    stamp = datetime.strptime(payload["generated_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    return CheckResult(target=payload.get("target", "a saved check"), generated_at=stamp, findings=findings)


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
    lines += [line for control in controls_in(result) for line in _text_control(control, groups[control.key])]
    lines += ["", f"Summary: {summary_line(result)}", PASS_NOTE]
    return "\n".join(lines)


# ---------------------------------------------------------------- JSON

def render_json(result: CheckResult, version: str) -> str:
    groups = by_control(result.findings)
    payload = {
        "tool": "exposure-window", "version": version, "schema": SCHEMA_VERSION, "command": "check",
        "target": result.target, "generated_at": result.generated_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "summary": summary(result), "needs_action": result.needs_action(),
        "findings": [finding_dict(f) for control in controls_in(result) for f in groups[control.key]],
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
    lines += [line for control in controls_in(result) for line in _markdown_control(control, groups[control.key])]
    lines += ["", PASS_NOTE]
    return "\n".join(lines)


# ---------------------------------------------------------------- SARIF

def sarif_location(where: str) -> Optional[dict]:
    """A SARIF location for a `check` finding's repository path, with its line when it has one.

    `check` findings point at a repository path, at "this machine" or at nothing;
    only the first has a place in the repository's Security tab.
    """
    if not where or where == THIS_MACHINE:
        return None
    path, separator, line = where.rpartition(":")
    has_line = bool(separator) and line.isdigit()
    location: dict = {"artifactLocation": {"uri": path if has_line else where}}
    if has_line:
        location["region"] = {"startLine": int(line)}
    return {"physicalLocation": location}


def _sarif_rule(finding_id: str) -> dict:
    guide, control = guidance_for(finding_id), control_for(finding_id)
    return {"id": finding_id, "name": finding_id, "shortDescription": {"text": control.title},
            "fullDescription": {"text": guide.why},
            "help": {"text": f"Done when: {guide.done_when}\nNext step: {guide.next_step}"},
            "properties": {"control": control.key, "control_number": control.number}}


def _sarif_result(finding: Finding, location: dict) -> dict:
    message = finding.title + (f" ({finding.evidence})" if finding.evidence else "")
    fingerprint = hashlib.sha256(f"{finding.id}|{finding.where}|{finding.title}".encode("utf-8")).hexdigest()[:32]
    return {"ruleId": finding.id, "level": SARIF_LEVELS[finding.status], "message": {"text": message},
            "locations": [location], "partialFingerprints": {"exposureWindow/v1": fingerprint}}


def render_sarif(result: CheckResult, version: str) -> str:
    actionable = [f for f in result.findings if f.status in ACTION_STATUSES]
    located = [(f, sarif_location(f.where)) for f in actionable]
    results = [_sarif_result(f, loc) for f, loc in located if loc]
    rule_ids = sorted({r["ruleId"] for r in results})
    run = {"tool": {"driver": {"name": "exposure-window", "version": version, "informationUri": INFO_URI,
                               "rules": [_sarif_rule(rid) for rid in rule_ids]}},
           "results": results,
           "properties": {"findingsWithoutAFile": len(located) - len(results)}}
    return json.dumps({"$schema": SARIF_SCHEMA, "version": "2.1.0", "runs": [run]}, indent=2, ensure_ascii=False)


RENDERERS: Dict[str, Callable[[CheckResult, str], str]] = {
    "text": render_text, "json": render_json, "markdown": render_markdown, "sarif": render_sarif,
}
