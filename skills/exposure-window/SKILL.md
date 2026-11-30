---
name: exposure-window
description: Checks a repository and this machine against Andrew Baker's six defence controls for autonomous attack frameworks such as ARTEX (an edge in front of everything, an egress gateway, daily patching, a small blast radius, containment you can undo, immutable backups), asks the questions no scan can answer, and writes a scorecard of his nine monthly measures and a six-month plan. Use when someone asks how exposed they are to automated attacks, wants a security posture check, asks about patch speed, containment, backups or the exposure window, or types /exposure-window. Read-only.
---

# exposure-window

This skill runs the exposure-window kit: read-only checks, a scorecard and a
six-month plan built on Andrew Baker's public advice. Andrew Baker (Group CIO,
Capitec) and Capitec have not reviewed or endorsed the kit. Say so when you
introduce it.

## Rules

1. **Change nothing.** Never edit infrastructure, settings or the user's code.
   The only files you may write are the drill log (when the user asks to
   record a drill) and report or answers files the user agrees to.
2. **Never probe hosts the user does not run.** Before `edge`, ask whether the
   user runs each host or has permission to test it. If not, do not run it.
3. **Never show a secret.** The tool reports a secret as a short digest with a
   file and line. Do not open the file to show it. Tell the user to rotate it.
4. **Unknown stays unknown.** When the user does not know an answer, record it
   as unknown. Never estimate a number for them.
5. **Containment is the user's to run.** The templates in the kit's
   `docs/containment.md` change live systems. Explain them; never run them.
6. **If nobody is there to answer**, as in a run with no person present, take
   the safe choice at every question: check only the current folder with
   `--no-host`, run no `edge`, record every interview answer as unknown, and
   write no files.

## Step 1: find the tool

Use the first of these that works:

1. `exposure-window` on the PATH.
2. `python3 <skill folder>/scripts/run.py`, where `<skill folder>` is the
   folder that holds this SKILL.md. Your harness shows that path when it loads
   the skill. On Windows, use `py` or `python` instead of `python3`. Python
   3.9 or later is needed.

Check it with `<tool> --version`. If neither works, or you have no shell (for
example in Claude Desktop or claude.ai), use **interview-only mode**: skip
Step 3 and build the scorecard yourself from the answers and the targets
below.

## Step 2: explain in one paragraph

Say this in your own words: autonomous attack frameworks scan, exploit and
move at machine speed, so the time an organisation takes to act has become its
main weakness. Baker's answer is the basics, applied faster: six controls run
as a six-month programme, measured by the **exposure window**, the time from a
weakness becoming exploitable to it being neutralised, reported as a median, a
95th percentile and a maximum.

## Step 3: run the check

Ask nothing first. Check the folder the user named, or else the current
folder, and leave this machine out:

```bash
<tool> check <folder> --no-host --format json
```

Read the JSON. Report the summary counts first, then each FAIL and each CHECK
with its `next_step`, grouped by control. Do not paste the whole report.
Mention the NOT MEASURED items in one line and say the interview covers them.

Then offer to check this machine as well: its EDR agent, its automatic
updates and any plaintext cloud keys. Run it only if the user says yes:

```bash
<tool> check <folder> --format json
```

To check whether public hosts sit behind an edge, and only for hosts the user
runs:

```bash
<tool> edge <host> [--origin <origin-ip>] --format json
```

## Step 4: ask what no scan can see

Ask one question at a time, in plain words, and wait for each answer. Accept
"I don't know" and record it as unknown. Each answer fills one key of the
scorecard answers file.

| # | Ask | Answers key |
|---|---|---|
| 1 | If a critical vulnerability were announced at 9am, how many hours until you knew every affected system? | `time_to_identify_exposure_hours` |
| 2 | For an exploited, internet-facing flaw, how many hours until a tested mitigation was in place? | `time_to_verified_containment_hours` |
| 3 | And how many hours until the fix was deployed everywhere? | `time_to_permanent_remediation_hours` |
| 4 | How many origins or admin interfaces can the internet reach without an identity-aware gateway? | `publicly_reachable_origins_and_admin` |
| 5 | What percentage of servers and laptops run EDR, and is it in prevention mode? | `edr_coverage_percent`, `edr_prevention_mode` |
| 6 | What percentage of users have phishing-resistant MFA, such as passkeys or security keys? | `phishing_resistant_mfa_percent` |
| 7 | When did you last test how far a compromised laptop can reach, and is that reach shrinking? | `lateral_movement_last_tested`, `lateral_movement_shrinking` |
| 8 | In your last drill, how many minutes did it take to seal off the affected area? | `seal_off_minutes` |
| 9 | How many critical systems do you have, and how many were restored at least twice in the last year? | `critical_systems`, `critical_systems_restored_twice_last_year` |

Then ask the question Baker asks of every board: who may isolate a compromised
system at 15:00 on a Wednesday, without a change board? Record the answer in
the plan, not in the answers file.

## Step 5: scorecard and plan

Ask before writing any file. With the tool:

```bash
<tool> scorecard --template > exposure-window-answers.json
```

Fill in the answers (leave unknowns as `null`), then:

```bash
<tool> scorecard --answers exposure-window-answers.json
<tool> plan <folder>
```

In interview-only mode, show the scorecard as a table with these targets,
which Baker calls his suggestions rather than an industry standard:

| # | Measure | Target |
|---|---|---|
| 1 | Time to identify exposure | Under 4 hours |
| 2 | Time to verified containment | Under 24 hours |
| 3 | Time to permanent remediation | Under 72 hours |
| 4 | Origins and admin interfaces reachable from the internet | Zero |
| 5 | EDR coverage | 100% of managed devices, in prevention mode |
| 6 | Phishing-resistant MFA | All users |
| 7 | Lateral movement reachability | Tested at least quarterly, shrinking each time |
| 8 | Detection to seal-off | Under 15 minutes, proven in drills |
| 9 | Restore tests | Every critical system, at least twice a year |

Mark each row as meets, misses or not measured, and label every figure from
the interview as self-reported. Never fill a blank with an
estimate.

## Step 6: close

Offer three things, and do none of them unless the user agrees:

- record past drills with `<tool> drill add --kind containment|restore
  --system "<name>" --minutes <n>`;
- run the check in CI in report-only mode with the kit's GitHub Action;
- read the kit's `PLAYBOOK.md` for the month-by-month programme.

The kit, its sources and his posts: https://github.com/CodeTonight-SA/exposure-window
