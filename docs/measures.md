# Measuring it

Andrew Baker argues that organisational latency only shrinks when someone
measures it. This page covers his headline measure, the exposure window, and the
nine numbers he would put in front of an executive committee every month. Words
in quotation marks are his. Andrew Baker and Capitec have not reviewed or
endorsed this kit.

## The exposure window

For any exposure, the exposure window is the time from the moment it became
exploitable to the moment it was effectively neutralised ([28 November, section
10][p28]). An exposure can be:

- a vulnerable service,
- a usable stolen credential,
- an unmanaged device, or
- standing privileged access.

It captures something that mean time to detect and mean time to respond miss:
how long you were vulnerable before anyone noticed. Two organisations can both
contain an incident ten minutes after an alert. If the first was exposed for ten
minutes and the second for six weeks, their dashboards look the same and their
outcomes do not.

### Report a distribution, never an average

He asks for three numbers:

- the **median**, which shows what normal looks like;
- the **95th percentile**, which shows how bad your bad days are;
- the **maximum**, which shows the forgotten server that will one day star in an
  incident report.

His reason: "averages are where long tails go to hide", and autonomous attackers
are good at finding long tails ([28 November, section 10][p28]).

### Five questions the exposure window answers

1. How long do internet-facing vulnerabilities remain exploitable?
2. How long do compromised credentials remain usable?
3. How long can an unmanaged device stay connected?
4. How long does unnecessary privileged access stay in place?
5. How long does it take to contain unexpected lateral movement?

When it is unclear when an exposure began, he asks you to "report that
uncertainty honestly rather than hiding it behind precise looking numbers"
([28 November, section 10][p28]).

### How `exposure-window window` computes it

The `window` command reads a log of exposures and prints the distribution. Each
record needs an identifier, the time the exposure became exploitable, and the
time it was neutralised, which stays blank while it is still open. A CSV file
looks like this:

```csv
id,kind,exploitable_at,neutralised_at
CVE-2026-0001,internet-facing-vulnerability,2026-11-02T09:00:00Z,2026-11-02T15:30:00Z
key-ci-deploy,usable-credential,2026-10-01,2026-11-20
laptop-0042,unmanaged-device,2026-11-25T08:00:00Z,
```

The rules are fixed and stated here, so a reader can repeat the arithmetic:

1. Times without a zone are read as UTC, and a date with no time is read as
   midnight UTC.
2. The length of an exposure is the time from `exploitable_at` to
   `neutralised_at`.
3. An exposure that is still open counts at its current age, marked as a lower
   bound. Leaving it out would hide exactly the long tail the maximum exists to
   show.
4. An exposure with no `exploitable_at` is counted, but left out of the
   arithmetic. The output says how many there were, following his advice to
   report uncertainty rather than hide it.
5. The median is the middle length after sorting, or the mean of the two middle
   lengths when the count is even.
6. The 95th percentile uses the nearest-rank method: sort the n lengths in
   ascending order, then take the length at position ceil(0.95 x n), counting
   from 1. For 20 lengths that is the 19th; for 10 lengths it is the 10th.
7. The maximum is the longest length.

With `--github OWNER/REPO`, the command reads the repository's security alerts
through the GitHub CLI (`gh`), which must already be signed in. It uses these
rules:

| Alert source | Exposure starts | Exposure ends |
|---|---|---|
| Dependabot alert | When GitHub raised the alert | When it was fixed, dismissed as inaccurate, dismissed because the vulnerable code is not used, or auto-dismissed. An alert dismissed as a tolerable risk, for lack of time, or because a fix has started still counts as open, because the weakness is still there. |
| Secret scanning alert | When GitHub raised the alert | When the secret was revoked. An alert closed as "won't fix" still counts as open. Alerts closed as a false positive, as test data, or because the detection pattern changed are left out. |

An alert source that the repository has not enabled, or that your account
cannot read, is reported as "not measured". It is never reported as zero.

## The nine monthly measures

He calls these targets "my suggestions rather than an industry standard", and
asks you to measure the real figure honestly before arguing about the target
([21 November, section 14][p21]).

| # | Measure | What it tells you | Suggested target |
|---|---|---|---|
| 1 | Time to identify exposure | Hours from a critical advisory to knowing every affected system | Under 4 hours |
| 2 | Time to verified containment of exploited internet-facing vulnerabilities | Hours from advisory to a tested compensating control or patch | Under 24 hours |
| 3 | Time to permanent remediation of exploited internet-facing vulnerabilities | Hours from advisory to the fix being deployed everywhere | Under 72 hours |
| 4 | Origins and admin interfaces reachable from the public internet, other than through an identity-aware gateway | Whether isolation is real | Zero |
| 5 | EDR coverage of servers and laptops | Whether you would see an attacker on a managed device | 100% of managed devices, in prevention mode |
| 6 | Users on phishing-resistant multi-factor authentication | How exposed you are to credential theft and reuse | All users |
| 7 | Tested lateral movement reachability | How far a compromised laptop can actually get, measured by testing | Tested at least quarterly, shrinking each time |
| 8 | Time from detection to seal-off | Whether an intruder stays in the area they entered | Under 15 minutes, proven in drills |
| 9 | Restore tests completed | Whether recovery works | Every critical system, at least twice a year |

`exposure-window scorecard` prints these nine rows. Where nobody has given it a
value, it prints "not measured" and never an estimate. A value that came from
your own answers is labelled self-reported. A value that came from a drill log
is labelled with its source.

## Patch targets by exploitability

Daily patching does not mean treating every vulnerability the same way. He sets
targets by exploitability and exposure, and separates two milestones ([21
November, section 8][p21]):

- **verified containment**: a compensating control that you have tested and
  that actually blocks the attack;
- **permanent remediation**: the patched version deployed everywhere.

| Situation | Verified containment | Permanent remediation |
|---|---|---|
| Actively exploited and reachable from the internet | Within 24 hours | Within 72 hours |
| Public exploit code, reachable from the internet, not yet seen exploited | Within 48 hours | Within 7 days |
| Exploited or weaponised, reachable only internally | Within 72 hours | Within 14 days |
| Vulnerable code present, but the affected function is not reachable | Not required | Next routine cycle, with the reachability decision recorded |

Systems that genuinely cannot meet these numbers go through a documented,
time-limited exception, with compensating controls and a named owner. They do
not quietly drift. Triage by evidence rather than by score: the CISA [Known
Exploited Vulnerabilities catalogue][kev], public exploit code, internet
exposure and the reachability of the vulnerable code path tell you far more than
a CVSS number. And start with an inventory you can query, because "you cannot
patch what you cannot find" ([21 November, section 8][p21]).

## The defensive time budget

He compares how long defensive work takes when it depends on people with the
objective he thinks we need ([28 November, section 9][p28]). He labels the
comparison illustrative rather than measured.

| Defensive activity | Human-dependent process | Emerging design objective |
|---|---|---|
| Identify exposed infrastructure | Days or weeks | Continuous |
| Detect suspicious activity | Minutes or hours | Seconds to minutes |
| Restrict compromised credentials | Hours | Minutes |
| Isolate compromised workloads | Hours | Minutes |
| Remediate critical exposed weaknesses | Days or weeks | Hours where feasible |
| Validate security controls | Periodic assessments | Continuous |

His summary of why this matters: "excellent detection wired into a slow response
process is still a slow security system" ([28 November, section 9][p28]).

[p21]: https://andrewbaker.ninja/2026/11/21/south-africas-cyber-hack-wave-ai-attackers-move-in-minutes-defenders-take-weeks/
[p28]: https://andrewbaker.ninja/2026/11/28/artex-is-just-the-beginning-the-next-6-to-12-months-of-autonomous-cyber-attacks/
[kev]: https://www.cisa.gov/known-exploited-vulnerabilities-catalog
