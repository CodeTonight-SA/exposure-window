# exposure-window

A free, read-only kit that turns Andrew Baker's six-month defence advice
against autonomous attack frameworks into a playbook, checks, a scorecard and a
plan that any AI coding assistant can run. Andrew Baker (Group CIO, Capitec)
and Capitec have not reviewed or endorsed this kit. It is an independent reading
of his public posts.

## The idea in one paragraph

Autonomous attack frameworks such as ARTEX scan, exploit and move at machine
speed, while most organisations still patch monthly and isolate a compromised
system only after a meeting. Baker's answer is the basics, applied faster: six
controls, run as a six-month programme in four overlapping workstreams, and
measured by one number he calls the **exposure window**. That is the time from a
weakness becoming exploitable to it being neutralised, reported as a median, a
95th percentile and a maximum.

## The six controls

1. Put an edge in front of everything that faces the internet.
2. Route all user and workload traffic through a security service edge.
3. Patch daily.
4. Shrink the blast radius: assume a breach, and limit where an attacker can go
   next.
5. Shrink the response time: automatic containment that you can undo, from
   month one.
6. Keep immutable backups, isolated from production credentials, and practise
   restoring from them.

## Read the playbook

- [PLAYBOOK.md](PLAYBOOK.md): the six controls, the four workstreams month by
  month, and a "Done when" test for every action
- [docs/measures.md](docs/measures.md): the exposure window, the nine monthly
  measures and the patch targets
- [docs/containment.md](docs/containment.md): reversible contain-and-undo
  templates
- [docs/options.md](docs/options.md): commercial and open-source options for
  each control, as examples rather than endorsements
- [docs/sources.md](docs/sources.md): his posts, and the primary reports he
  cites

## Install the AI skill

One skill, `skills/exposure-window/SKILL.md`, works in every tool below. It
explains the kit, runs the check, asks the questions no scan can answer, one
at a time, and writes the scorecard and the plan. It never changes anything,
never probes a host you do not run, and never shows a secret.

| Tool | Install |
|---|---|
| Claude Code | `claude plugin marketplace add CodeTonight-SA/exposure-window`, then `claude plugin install exposure-window@exposure-window` ([details](docs/install/claude-code.md)) |
| Codex | `codex plugin marketplace add https://github.com/CodeTonight-SA/exposure-window`, then `codex plugin add exposure-window@exposure-window` ([details](docs/install/codex.md)) |
| Gemini CLI | `gemini extensions install https://github.com/CodeTonight-SA/exposure-window` ([details](docs/install/gemini-cli.md)) |
| OpenCode | `./install.sh --apply --only opencode` from a clone ([details](docs/install/opencode.md)) |
| Cursor, GitHub Copilot | `./install.sh --apply --only generic` from a clone ([details](docs/install/other-tools.md)) |
| GitHub Actions | `uses: CodeTonight-SA/exposure-window@v0.1.0`, report-only by default; pin it to its commit ([details](docs/install/github-action.md)) |
| Claude Desktop, claude.ai | Upload `SKILL.md`; it runs as an interview ([details](docs/install/other-tools.md)) |

`./install.sh` with no options shows what it would install for every tool it
finds, and changes nothing. Add `--apply` to install. On Windows, use
`.\install.ps1`, with `-Apply`.

## Check a repository

The command needs Python 3.9 or later and nothing else. From a clone of this
repository:

```bash
python3 -m exposure_window check /path/to/your/repo
```

Each finding says why it matters, when it is done and what to do next. A run
exits 0 when nothing needs action, 1 when a finding does, and 2 for a usage
error. Useful options:

- `--format json` or `--format markdown` for a machine-readable or shareable
  report, and `--format sarif` for GitHub code scanning;
- `--no-host` to skip the checks on this machine, for example in CI;
- `--report-only` to always exit 0, so you can add the check to CI before you
  are ready to enforce it.

A finding is one of four kinds. **FAIL** means the evidence shows a gap.
**CHECK** means the scan saw something that is often a gap but cannot be sure.
**PASS** means the scan found what the control needs. **NOT MEASURED** means
the scan cannot see it, and it never guesses.

### What `check` reads

| Control | What `check` looks at |
|---|---|
| 1. Edge | Terraform rules that serve ports 80 or 443 to the whole internet, whether the code defines an edge or web application firewall, and administrative and database ports open to the internet |
| 2. Egress | Terraform rules that allow all outbound traffic, Kubernetes default-deny egress policies, and a security service edge client on this machine |
| 3. Patch | Dependabot or Renovate update schedules, how long each lockfile has gone unchanged in git, images with no version or digest, and automatic updates on this machine |
| 4. Blast radius | Wildcard permissions, long-lived keys created in code, instance metadata version 1, privileged or host-network containers, secrets in code, and plaintext cloud keys on this machine |
| 5. Response | Runbooks with an undo step, threat detection in cloud code, an EDR agent on this machine, and the age of the last containment drill |
| 6. Recovery | Object lock or vault lock on backups in code, and the age of the last successful restore drill |

It reads Terraform for AWS, Azure and Google Cloud, Kubernetes manifests,
Compose files and Dockerfiles, and checks CloudFormation for wildcard
permissions and instance metadata settings. A secret is reported as a short
digest with its file and line, never as its value. Cloud keys on this machine
are counted, never read out. Inside a git checkout it reads the files git
would track; list any others to skip in `.exposure-window-ignore`, one glob per
line.

## The other commands

Every command takes `--format text`, `json` or `markdown`, and `check` also takes `sarif`.

**`edge HOST...`** asks whether each host answers through an edge, from DNS
and the response headers of one HTTPS request. With `--origin IP` and one
host, it also asks whether the origin answers direct requests, which would let
an attacker go round the edge. It makes only the requests a browser makes, to
at most 20 hosts you name. Name only hosts you run.

```bash
python3 -m exposure_window edge www.example.com --origin <origin-ip>
```

**`window FILE`** prints the exposure-window distribution (median, 95th
percentile and maximum) from a CSV or JSON log of exposures.
**`window --github OWNER/REPO`** builds the same log from the repository's
Dependabot and secret scanning alerts, through a signed-in GitHub CLI. The
rules are in [docs/measures.md](docs/measures.md).

**`scorecard`** prints the nine monthly measures with his suggested targets.
`scorecard --template` prints an answers file to fill in, and `scorecard
--answers answers.json` reads it. Anything left empty prints "not measured".

**`plan`** turns the gaps a check finds into a six-month plan in four
workstreams, with an owner and a "Done when" test for each action, plus the
playbook actions no scan can see. `plan --from check.json` builds it from
saved `check --format json` output.

**`drill add`** records a containment or restore drill in
`exposure-window-drills.csv`, and **`drill list`** shows the recorded drills.
This is the only command that writes a file.

```bash
python3 -m exposure_window drill add --kind containment --system "payments seal-off" --minutes 12
```

## What this kit does not do

- It changes nothing it checks. Every check reads, and none of them fixes,
  blocks or isolates anything. Two things write files, and only when you ask:
  `drill add` appends to the drill log, and the installers, run with
  `--apply`, copy the skill into your AI tools' folders. The GitHub Action
  also writes the SARIF report you ask it for.
- It does not scan other people's systems. The `edge` command makes the same
  requests a web browser makes, to hosts you name. Name only hosts you run.
- It does not prove that a control works. A pass means the scan found what the
  control needs. The "Done when" test in the playbook is the proof.
- It does not replace a security team, a penetration test or the tools in
  [docs/options.md](docs/options.md). Most of the six controls are
  organisational, so a scan sees only a slice of them. It does not run the
  scanners it names.
- It does not promise every version of every AI tool. Each install page names
  the version it was checked with. The command line needs Python 3.9 or later.

## Status

Version 0.1.0 is the first release. [CHANGELOG.md](CHANGELOG.md) lists what is
in it, and each release carries `SHA256SUMS` and a build provenance
attestation, so you can check a download before you trust it (see
[SECURITY.md](SECURITY.md)). Ideas for later versions are the repository's
issues labelled `idea`.

## Provenance

```text
V>> (the author's signature)
___
With assistance of
  Claude Opus 5.5 (claude-opus-5-5): drafting and code
  DeepSeek V4 Pro, Grok 4.6, Gemini 4 Carbon, Qwen 3.7 Plus: a cross-check of the source reading
  GPT-OSS 120B on Groq, Grok 4.5: ideas for the optional parts, ranked by Jev (TypeSafe's decision model)
  DeepSeek Flash, Qwen4-Max, Grok 4.3, with Gemini 4 Carbon as judge: review of every pull request
```

## Licence

[MIT](LICENSE).
