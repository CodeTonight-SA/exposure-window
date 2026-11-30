"""The six controls, the four workstreams, and the guidance behind every finding.

The wording restates Andrew Baker's public advice (see docs/sources.md). He
has not reviewed or endorsed this kit.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Tuple


@dataclass(frozen=True)
class Control:
    key: str
    number: int
    title: str
    workstream: str


@dataclass(frozen=True)
class Workstream:
    key: str
    title: str
    months: str


@dataclass(frozen=True)
class Guidance:
    control: str
    why: str
    done_when: str
    next_step: str


CONTROLS: Tuple[Control, ...] = (
    Control("edge", 1, "An edge in front of everything internet-facing", "attack-surface"),
    Control("egress", 2, "All user and workload traffic through a security service edge", "attack-surface"),
    Control("patch", 3, "Patch daily", "attack-surface"),
    Control("blast-radius", 4, "Shrink the blast radius", "blast-radius"),
    Control("response", 5, "Shrink the response time with containment you can undo", "response-time"),
    Control("recovery", 6, "Immutable, isolated backups and practised restores", "recovery-time"),
)
CONTROL_BY_KEY: Dict[str, Control] = {c.key: c for c in CONTROLS}

WORKSTREAMS: Tuple[Workstream, ...] = (
    Workstream("attack-surface", "Reduce the attack surface", "heaviest in months 1 and 2"),
    Workstream("blast-radius", "Reduce the blast radius", "heaviest in months 2 to 4"),
    Workstream("response-time", "Reduce the response time", "from month 1, heaviest in months 4 to 6"),
    Workstream("recovery-time", "Reduce the recovery time", "from month 1, continuous"),
)

_EDGE_WHY = ("Automated scanners find an exposed origin within hours. An edge, meaning a CDN with a web "
             "application firewall and bot management, takes the scanning and exploit attempts first.")
_EDGE_DONE = "Every public hostname answers through the edge, and the origin refuses direct requests."
_EGRESS_WHY = "A compromised machine that can reach any address can download tools and send your data out."
_SSE_DONE = ("Every managed device sends its traffic through the security service edge, and a test connection "
             "to an unapproved destination is blocked or logged.")
_BOT_WHY = ("Attackers turn a published fix into an exploit within days, so a dependency that waits for a "
            "monthly update stays open for weeks.")
_BOT_DONE = ("An update bot opens dependency pull requests at least daily, and they are merged within the patch "
             "targets in docs/measures.md.")
_HOST_UPDATES_WHY = "A machine that waits for someone to install updates stays exposed for as long as they wait."
_HOST_UPDATES_DONE = "Automatic security updates are on, and they install within a day."
_IMDS_WHY = ("Instance metadata service version 1 lets a server-side request forgery read the instance's "
             "cloud credentials.")
_IMDS_DONE = "No instance allows IMDSv1."
_EDR_WHY = ("Endpoint detection and response (EDR) is often the first thing to notice an attacker who came in "
            "through an unknown flaw, and attackers look for machines that do not run it.")
_EDR_DONE = "EDR runs on every server and laptop, in prevention mode."
_RUNBOOK_DONE = ("Each containment action is written down with an undo step and a verify step, and has been "
                 "tested on a pilot group.")
_DRILL_WHY = "A containment step nobody has rehearsed recently will not run in 15 minutes when it matters."
_DRILL_DONE = "A containment drill ran in the last 90 days, and the seal-off took under 15 minutes."
_BACKUP_WHY = ("An attacker who holds your production credentials will delete any backup those credentials "
               "can delete.")
_BACKUP_DONE = "Backups are immutable and sit behind credentials that production cannot use."
_RESTORE_WHY = "A backup that nobody has restored from is untested, so nobody knows whether it works."
_RESTORE_DONE = "Every critical system was restored at least twice in the last year, and each restore was timed."
_DETECT_WHY = "A cloud account without threat detection raises no alarm when a stolen credential is used."
_DETECT_DONE = ("Threat detection is on in every account and region, and its alerts reach someone who can act "
                "on them.")

GUIDANCE: Dict[str, Guidance] = {
    # 1. Edge
    "edge.public-ingress-no-edge": Guidance(
        "edge", _EDGE_WHY, _EDGE_DONE,
        "Put the service behind your edge, then let the origin accept traffic only from the edge's address "
        "ranges. Prove it with `exposure-window edge <host> --origin <ip>`."),
    "edge.edge-in-code": Guidance(
        "edge", "The code defines an edge, but an origin that still answers direct requests lets an attacker "
        "go round it.", _EDGE_DONE,
        "Run `exposure-window edge <host> --origin <ip>` for each public service."),
    "edge.admin-port-open": Guidance(
        "edge", "Administrative and database ports open to the whole internet are among the first things "
        "automated tools find and attack.",
        "No administrative port is reachable from outside the allowlist.",
        "Allow the port only from a management network or through an identity-aware gateway."),
    "edge.host-behind-edge": Guidance(
        "edge", _EDGE_WHY, _EDGE_DONE,
        "Prove that the origin refuses direct requests with `exposure-window edge <host> --origin <ip>`."),
    "edge.host-no-edge": Guidance(
        "edge", _EDGE_WHY, _EDGE_DONE,
        "Put the host behind an edge. If it already uses one this scan does not recognise, confirm it with "
        "your provider's documentation."),
    "edge.host-unreachable": Guidance(
        "edge", "The scan could not resolve or reach this host, so it cannot see what serves it.", _EDGE_DONE,
        "Check the name, and run the command from a network that can reach the host."),
    "edge.origin-answers": Guidance(
        "edge", "An origin that answers direct requests lets an attacker go round the edge and its firewall.",
        _EDGE_DONE,
        "Let the origin accept traffic only from your edge's published address ranges, or reach it through a "
        "tunnel."),
    "edge.origin-silent": Guidance(
        "edge", "An origin that answers direct requests lets an attacker go round the edge and its firewall.",
        _EDGE_DONE,
        "Repeat the test from another network, because the origin may allow this network specifically."),
    "edge.no-iac": Guidance(
        "edge", "There is no infrastructure code here, so the scan cannot see what faces the internet.",
        "Every internet-facing asset is listed with an owner, and each answers through the edge.",
        "Run `exposure-window edge <host>` for each public hostname you run."),
    # 2. Egress
    "egress.open-egress": Guidance(
        "egress", _EGRESS_WHY,
        "Workloads reach the internet only through an egress gateway or an allowlist, and a test connection "
        "to an unapproved destination is blocked or logged.",
        "Replace the allow-all rule with the destinations the workload needs, or send its traffic through an "
        "egress proxy."),
    "egress.k8s-no-default-deny": Guidance(
        "egress", _EGRESS_WHY,
        "Every namespace has a default-deny egress policy, and each pod gets only the egress it needs.",
        "Add a NetworkPolicy with `podSelector: {}` and `policyTypes: [Egress]` to each namespace, then allow "
        "specific destinations."),
    "egress.k8s-default-deny": Guidance(
        "egress", _EGRESS_WHY,
        "Every namespace has a default-deny egress policy, and each pod gets only the egress it needs.",
        "Check that your cluster's network plugin enforces network policies."),
    "egress.host-sse-client": Guidance(
        "egress", _EGRESS_WHY, _SSE_DONE,
        "Check that split tunnelling does not exempt the traffic that matters."),
    "egress.host-no-sse-client": Guidance(
        "egress", _EGRESS_WHY, _SSE_DONE,
        "If this machine is managed, check that its traffic goes through your security service edge. If it "
        "is a personal machine, it should not be able to reach production at all."),
    # 3. Patch
    "patch.no-update-bot": Guidance(
        "patch", _BOT_WHY, _BOT_DONE,
        "Add `.github/dependabot.yml` with `interval: daily` for each ecosystem, or configure Renovate."),
    "patch.update-bot-slow": Guidance(
        "patch", _BOT_WHY, _BOT_DONE, "Set every update schedule to daily."),
    "patch.update-bot-daily": Guidance(
        "patch", _BOT_WHY, _BOT_DONE, "Review and merge the update pull requests within the patch targets."),
    "patch.lockfile-stale": Guidance(
        "patch", "This lockfile has not changed for a long time, so no dependency fix has landed in that time.",
        _BOT_DONE, "Update the dependencies, and let an update bot keep them current."),
    "patch.lockfile-age-unknown": Guidance(
        "patch", "Without git history the scan cannot tell when the dependencies last changed.", _BOT_DONE,
        "Run the check inside a git checkout."),
    "patch.image-unpinned": Guidance(
        "patch", "An image with no fixed version or digest cannot be inventoried: you cannot prove which "
        "version runs, so you cannot prove that it is patched.",
        "Every image names a version or a digest, and an update bot moves them forward.",
        "Pin the image to a version tag or a digest, and let your update bot move it."),
    "patch.host-auto-updates-on": Guidance(
        "patch", _HOST_UPDATES_WHY, _HOST_UPDATES_DONE, "Keep automatic updates on."),
    "patch.host-auto-updates-off": Guidance(
        "patch", _HOST_UPDATES_WHY, _HOST_UPDATES_DONE, "Turn on automatic security updates."),
    "patch.host-auto-updates-unknown": Guidance(
        "patch", _HOST_UPDATES_WHY, _HOST_UPDATES_DONE,
        "Check in the system settings that automatic security updates are on."),
    # 4. Blast radius
    "blast.wildcard-action": Guidance(
        "blast-radius", "A policy that allows every action turns one stolen credential into full control.",
        "No policy grants every action.",
        "Replace the wildcard with the actions the role needs. Tools such as AWS IAM Access Analyzer can "
        "suggest them from real use."),
    "blast.service-wildcard": Guidance(
        "blast-radius", "Allowing every action of a service on every resource is broader than most roles need.",
        "Service-wide wildcards are justified in writing, or replaced with named actions and resources.",
        "Narrow the actions, the resources, or both."),
    "blast.long-lived-key": Guidance(
        "blast-radius", "A long-lived key created in code stays valid until someone rotates it, and it leaks "
        "through state files, logs and laptops.",
        "No long-lived access keys are created in code, and workloads use short-lived credentials or "
        "workload identities.",
        "Replace the key with a role, a workload identity or a short-lived credential."),
    "blast.imdsv1-allowed": Guidance(
        "blast-radius", _IMDS_WHY, _IMDS_DONE, 'Set `http_tokens = "required"` in `metadata_options`.'),
    "blast.imds-unset": Guidance(
        "blast-radius", _IMDS_WHY, _IMDS_DONE,
        'Set `metadata_options { http_tokens = "required" }` explicitly, so the setting does not depend on '
        "the image's default."),
    "blast.privileged-container": Guidance(
        "blast-radius", "A privileged container, or one on the host's network or process namespace, can "
        "take over the machine it runs on.",
        "No workload runs privileged, on the host network or in the host process namespace, unless it is a "
        "documented exception.",
        "Remove the setting, or document the exception and isolate the workload."),
    "blast.secret-in-code": Guidance(
        "blast-radius", "A secret in code is readable by everyone who can read the repository, its history "
        "and anything built from it. A password in a front-end bundle is readable by everyone who loads the "
        "page.",
        "No secret is stored in code, and every secret that ever was has been rotated.",
        "Rotate the secret first, then move it to a secret store. Deleting it from the latest commit does "
        "not remove it from history."),
    "blast.host-plaintext-cloud-keys": Guidance(
        "blast-radius", "Plaintext cloud keys on a laptop are one of the first things an attacker looks for "
        "after compromising it.",
        "No long-lived cloud keys are stored in plaintext, and sessions are short-lived.",
        "Use single sign-on or short-lived sessions instead of stored keys."),
    # 5. Response
    "response.no-runbook": Guidance(
        "response", "Containment negotiated during an incident is too slow. It has to be written down and "
        "rehearsed before.", _RUNBOOK_DONE, "Start from the templates in docs/containment.md."),
    "response.runbook-no-undo": Guidance(
        "response", "Nobody will dare to automate a containment step that has no undo step.", _RUNBOOK_DONE,
        "Add an undo step and a verify step to each containment action."),
    "response.runbook-with-undo": Guidance(
        "response", "Containment you can undo is containment you can automate.", _RUNBOOK_DONE,
        "Rehearse it, and record the drill with `exposure-window drill add`."),
    "response.host-edr": Guidance(
        "response", _EDR_WHY, _EDR_DONE, "Check that it runs in prevention mode, not only detection mode."),
    "response.host-no-edr": Guidance(
        "response", _EDR_WHY, _EDR_DONE,
        "If this machine is managed, check that its EDR agent is installed and running. The scan knows a "
        "fixed list of agent names, so it can miss yours."),
    "response.no-detection-in-code": Guidance(
        "response", _DETECT_WHY, _DETECT_DONE,
        "Turn on your provider's threat detection, for example Amazon GuardDuty, Microsoft Defender for "
        "Cloud or Google Security Command Center."),
    "response.detection-in-code": Guidance(
        "response", _DETECT_WHY, _DETECT_DONE,
        "Check that its alerts reach a person, and that clear threats can trigger containment you can undo."),
    "response.drill-stale": Guidance(
        "response", _DRILL_WHY, _DRILL_DONE,
        "Run a containment drill and record it with `exposure-window drill add --kind containment`."),
    "response.drill-failed": Guidance(
        "response", _DRILL_WHY, _DRILL_DONE, "Fix what failed, then run the drill again and record it."),
    "response.drill-slow": Guidance(
        "response", _DRILL_WHY, _DRILL_DONE,
        "Find the slowest step, automate or pre-approve it, then drill again until the seal-off takes under 15 "
        "minutes."),
    "response.drill-recent": Guidance(
        "response", _DRILL_WHY, _DRILL_DONE, "Keep drilling, and start one from a compromised laptop."),
    "response.drill-not-recorded": Guidance(
        "response", _DRILL_WHY, _DRILL_DONE,
        "Record your drills with `exposure-window drill add`, or answer the drill questions in the interview."),
    # 6. Recovery
    "recovery.backups-mutable": Guidance(
        "recovery", _BACKUP_WHY, _BACKUP_DONE,
        "Turn on object lock or vault lock, and move backup administration to separate credentials."),
    "recovery.backups-immutable": Guidance(
        "recovery", _BACKUP_WHY, _BACKUP_DONE, "Practise restoring from them."),
    "recovery.no-backups-in-code": Guidance(
        "recovery", "The scan found no backup resources in this code.", _BACKUP_DONE,
        "If your backups are managed elsewhere, answer the backup questions in the interview."),
    "recovery.restore-drill-stale": Guidance(
        "recovery", _RESTORE_WHY, _RESTORE_DONE,
        "Run a restore drill and record it with `exposure-window drill add --kind restore`."),
    "recovery.restore-drill-recent": Guidance(
        "recovery", _RESTORE_WHY, _RESTORE_DONE, "Keep restoring, at realistic scale."),
    "recovery.restore-not-recorded": Guidance(
        "recovery", _RESTORE_WHY, _RESTORE_DONE,
        "Record restore drills with `exposure-window drill add --kind restore`, or answer the restore "
        "questions in the interview."),
}


def guidance_for(finding_id: str) -> Guidance:
    """The guidance for a finding id. Every id a check emits must be listed above."""
    return GUIDANCE[finding_id]


def control_for(finding_id: str) -> Control:
    return CONTROL_BY_KEY[guidance_for(finding_id).control]
