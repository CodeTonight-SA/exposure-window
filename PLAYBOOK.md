# The six-month playbook

This page restates Andrew Baker's six-month defence programme in a form a team
can run. He wrote it in three public posts in November 2026 ([17 November][p17],
[21 November][p21] and [28 November][p28]) and summarised it on LinkedIn. Words
in quotation marks are his, and each quote links to the post it comes from.
Everything else is this kit's reading of his advice. Andrew Baker and Capitec have not
reviewed or endorsed this kit.

## Why six months, and why now

Autonomous attack frameworks such as ARTEX already have forks, siblings and a
commercial "Pro" version, and some run on models with their refusals removed.
Today they are clumsy. His point is that fixing them needs no breakthrough:
"ordinary engineering, cheaper inference and a few hundred motivated people
with poor moral compasses will probably be enough" ([28 November,
introduction][p28]).

He publishes a forecast with a confidence level on each line. He rates three
changes "very high": a more fragmented ecosystem of frameworks, a lower cost of
sustained attack, and faster exploitation of newly disclosed weaknesses. He
rates routine autonomous discovery of zero days "low" ([28 November, section
8][p28]).

So the danger he names is not a new weapon. It is the time defenders take to
act: "Organisational latency has stopped being an efficiency problem and become
a vulnerability in its own right" ([28 November, section 12][p28]). He runs the
programme over six months rather than twelve because "the defences need to land
before the threat matures, not alongside it" ([28 November, section 11][p28]).

The controls themselves are not new. "The fundamentals of cybersecurity haven't
stopped working", he writes, and "what has changed is the speed at which they
need to be applied" ([28 November, conclusion][p28]).

He will mark his forecast against what actually happens in May 2027 and again
in November 2027, and publish both scorecards ([28 November, section 8][p28]).
If the changes he rates "very high" have not arrived by then, the case for six
months rather than twelve is weaker.

## The six controls

| # | Control | What it stops |
|---|---|---|
| 1 | Put an edge (a CDN with a web application firewall and bot management) in front of everything that faces the internet | Automated scanning and exploit attempts reach the edge before they reach you |
| 2 | Route all user and workload traffic through a security service edge | A compromised machine cannot freely reach out or move data out |
| 3 | Patch daily, with targets set by exploitability | A monthly patch cycle gives an attacker that never sleeps weeks of open doors |
| 4 | Shrink the blast radius: assume a breach and limit where an attacker can go next | One compromised laptop or credential cannot reach everything |
| 5 | Shrink the response time: automatic containment that you can undo, starting in month one | The attacker is stopped in minutes, not after a Tuesday change board |
| 6 | Back everything up immutably, isolated from production credentials, and practise restoring | You can recover cleanly when something does get through |

He names products such as Cloudflare, Zscaler, Netskope and Rubrik, and says
plainly: "Where I name products, they are examples of the category rather than
endorsements" ([28 November, section 11][p28]). This kit follows the same rule.
[docs/options.md](docs/options.md) lists commercial and open-source examples for
each control.

## Four workstreams over six months

The six controls fall into four workstreams. They overlap rather than run one
after another, because an attacker who reaches privileged access in three hours
will not wait until month five for your containment work to start.

```text
Month                   1     2     3     4     5     6
Reduce attack surface   ##### ##### ..... ..... ..... .....   heaviest in months 1-2
Reduce blast radius     ..... ##### ##### ##### ..... .....   heaviest in months 2-4
Reduce response time    ..... ..... ..... ##### ##### #####   starts month 1, heaviest 4-6
Reduce recovery time    ..... ..... ..... ..... ..... .....   starts month 1, continuous

##### = main effort   ..... = work continues at a lower level
```

Every action below has a "Done when" test. Keep the test even if you change the
owner, because, in his words, "we looked at it" isn't done ([17 November,
section 7][p17]). The owners are roles from his checklist. Rename them to fit
your organisation.

The last column says what this kit can check for you. "interview" means no scan
can see it, so the AI skill asks you instead and records your answer as
self-reported.

### Workstream 1: reduce the attack surface (months 1 and 2)

This workstream carries controls 1, 2 and 3, plus the ordinary weaknesses that
autonomous tools find first.

| Action | Owner | Done when | Kit |
|---|---|---|---|
| Discover every internet-facing asset, continuously, including peripheral portals, mobile backends and legacy services | Network or platform lead | One query lists every internet-facing asset with an owner, including container images, bundled runtimes and suppliers' hosted services | interview |
| Put an edge in front of everything internet-facing | Network or platform lead | Every public hostname answers through the edge, and no origin answers a direct request | `edge`, `check` |
| Validate that the web application firewall normalises input | Application security lead | Plain, encoded, double-encoded and mixed-case test payloads are all logged in staging | interview |
| Take administrative interfaces off the internet | Network or platform lead | No admin path is reachable from outside the allowlist, and there are no open directory listings | `check`, interview |
| Route user and workload traffic through a security service edge | Network or platform lead | A test connection to an unapproved destination, from a managed laptop and from a workload, is blocked or logged | `check` |
| Patch internet-facing systems daily, with the targets in [docs/measures.md](docs/measures.md) | Vulnerability management lead | Every confirmed exposure is patched or has a dated, risk-accepted exception with a named owner | `check`, `window` |
| Pre-approve emergency patches as a standing change type | Change manager | Emergency patches for the web server, runtime and operating system ship with automated tests, a canary and automatic rollback, without a meeting | interview |
| Scan code and pipelines for embedded secrets, and rotate historically exposed keys | Identity and cloud leads | Every key past policy, or found in code, a backup or an export, has been rotated | `check` |
| Close multi-factor authentication and legacy authentication gaps | Identity lead | The policy ran in report-only mode for a week, affected accounts were fixed, and the policy is enforced on all remote, admin and cloud access | interview |
| Close endpoint detection and response (EDR) coverage gaps | Endpoint lead | Every unmanaged asset is owned and excepted, and prevention mode is confirmed on every host group | `check`, interview |
| Review vendor and third-party access | Identity lead with procurement | Every application permission has a named business owner, and anything unrecognised or unused is revoked | interview |

### Workstream 2: reduce the blast radius (months 2 to 4)

This workstream carries control 4. Being on the internal network, or signed in
through the corporate identity provider, should not on its own grant broad
technical authority.

| Action | Owner | Done when | Kit |
|---|---|---|---|
| Segment networks, and prove the segmentation with a test | Network lead | A test from a compromised-laptop position shows what it could and could not reach, repeated at least quarterly, with the reachable set shrinking each time | interview |
| Replace long-lived keys with short-lived credentials and workload identities | Cloud lead | No long-lived access keys are created in code, cloud keys work only from your own network, and access expires within hours | `check` |
| Remove wildcard permissions | Cloud lead | No policy grants every action, and service-wide wildcards are justified in writing | `check` |
| Require instance metadata service version 2 (IMDSv2) and SAML signature validation | Cloud and application security leads | No instance allows IMDSv1, and every SAML application rejects an unsigned test assertion | `check`, interview |
| Remove privileged and host-network containers | Platform lead | No workload runs privileged, on the host network or in the host process namespace, unless it is a documented exception | `check` |
| Separate development from production, and isolate management infrastructure | Platform lead | A developer credential cannot change production, and management systems are reachable only from a management network | interview |

### Workstream 3: reduce the response time (from month 1, heaviest in months 4 to 6)

This workstream carries control 5. Start with containment that is cheap to
undo, such as disabling a credential used from an impossible location, or
isolating a laptop that EDR is confident is compromised. Then widen it.
[docs/containment.md](docs/containment.md) has contain-and-undo templates.

| Action | Owner | Done when | Kit |
|---|---|---|---|
| Prepare reversible containment for a pilot group | Incident response lead | Owners approved the pilot group, the workflow is live for it, the account containment script is tested, and a tabletop exercise measured the time from alert to containment | `check` |
| Pre-build a seal-off at five levels: one server, a group of servers, one application, a partner connection and a whole business area | Incident response lead | Each level applies in one step and reverses in one step, has been proven on test systems, and seals off within 15 minutes of detection in a drill | `drill`, `scorecard` |
| Write down when containment runs automatically | Security lead with business owners | A written rule sets automation by detection confidence and business impact, and an on-duty engineer confirms or reverses each automatic action within minutes | interview |
| Detect credential spraying | Security operations lead | The queries run as scheduled alerts, and a controlled test spray raises an alert that someone acts on | interview |
| Add decoys: fake credentials, decoy hosts and canary tokens | Security operations lead | A test touch on each decoy raises a high-confidence alert | interview |
| Keep logs that an attacker cannot delete | Security operations lead | Central logs sit under separate credentials, and a test deletion with production credentials fails | interview |
| Treat defensive AI as privileged infrastructure | Security lead | Every AI agent in the response path has tightly limited permissions and a full audit trail | interview |
| Rehearse the response | Incident response lead | Breach drills run regularly, and at least one starts from a compromised engineer's laptop | `drill` |

He is clear about the goal: "what we need is machine speed defence, not
uncontrolled defence" ([28 November, section 11][p28]). Automate the first
response for clear threats on systems that are cheap to isolate. Send lower
confidence signals, or isolation that would take down a critical service, to a
person first ([21 November, section 12][p21]).

### Workstream 4: reduce the recovery time (from month 1, continuous)

This workstream carries control 6. Something will eventually get through, so the
question becomes how quickly and cleanly you recover. "A backup you have never
restored from is a hypothesis, not a control" ([28 November, section 11][p28]).

| Action | Owner | Done when | Kit |
|---|---|---|---|
| Make backups immutable and isolate them from production credentials | Backup owner | An administrator of your identity provider cannot delete or change the backups, because they sit behind separate credentials with object lock or vault lock | `check` |
| Practise restoring, at realistic scale | Backup owner with system owners | Every critical system was restored at least twice in the last year, with the time each restore took recorded | `drill`, `check`, `scorecard` |

## The three board tests

He turns his Monday-morning questions into tests with a clock, because "a test
can be failed and a question can always be answered optimistically" ([21
November, section 6][p21]). Ask for a demonstration, not an assurance.

1. If a critical internet-facing vulnerability is disclosed at 9am, can you
   prove by 1pm which of your systems are exposed? The list must come from an
   inventory that includes containers, bundled runtimes and suppliers' hosted
   services.
2. Can you deploy a verified mitigation before the end of the same day without
   a change advisory board? That needs a pre-approved emergency change path,
   automated testing and rollback, and someone with the authority to use it at
   3pm on a Wednesday.
3. If an attacker compromises an employee's laptop, can you demonstrate that it
   cannot reach your critical systems? The only convincing answer is a recent
   test.

## Report first, enforce second

His checklist runs new policies in report-only mode before enforcing them, for
example a legacy-authentication block that runs in report-only mode for a week
first ([17 November, section 7][p17]). This kit works the same way. Every
command is read-only, and `exposure-window check --report-only` always exits 0,
so you can add it to CI before you are ready to fail a build on it.

## Measure it

His headline measure is the exposure window: the time from a weakness becoming
exploitable to it being neutralised, reported as a median, a 95th percentile and
a maximum. [docs/measures.md](docs/measures.md) explains it, along with his nine
monthly measures and his patch targets.

[p17]: https://andrewbaker.ninja/2026/11/17/artex-ai-cyber-attacks-whats-happening-and-how-to-defend-against-them/
[p21]: https://andrewbaker.ninja/2026/11/21/south-africas-cyber-hack-wave-ai-attackers-move-in-minutes-defenders-take-weeks/
[p28]: https://andrewbaker.ninja/2026/11/28/artex-is-just-the-beginning-the-next-6-to-12-months-of-autonomous-cyber-attacks/
