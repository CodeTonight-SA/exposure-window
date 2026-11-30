# Changelog

Every release is recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[semantic versioning](https://semver.org/).

## [0.1.0] - 2026-11-30

The first release: Andrew Baker's six controls, his exposure window and his
nine monthly measures, as documents, a command line, and one AI skill for
every coding tool. Andrew Baker and Capitec have not reviewed or endorsed it.

### Added

- `PLAYBOOK.md`: the six controls as a six-month programme in four
  workstreams, with a "Done when" test for every action.
- `docs/`: how the exposure window is computed, the nine measures and their
  targets, commercial and open-source options per control, reversible
  containment templates, and every source with its link.
- `exposure-window check`: read-only checks of a repository and this machine
  against the six controls. Each finding says fail, check, pass or not
  measured, why it matters, what "done" looks like and the next step.
  Output as text, JSON, Markdown or SARIF; `--report-only` always exits 0.
  Files with Windows or old Mac line endings read the same as Unix ones.
- `exposure-window edge`: whether public hosts you run sit behind an edge,
  and whether an origin answers directly.
- `exposure-window window`: the exposure window (median, 95th percentile,
  maximum, open now) from a CSV or JSON log, or from a GitHub repository's
  Dependabot and secret scanning alerts.
- `exposure-window scorecard`: the nine monthly measures against Baker's
  targets, with "not measured" wherever the figure is unknown.
- `exposure-window plan`: a six-month plan from the gaps found, with owners
  and "Done when" tests.
- `exposure-window drill add` and `drill list`: a log of containment and
  restore drills, which `check` and `scorecard` read.
- The `exposure-window` skill, with a Claude Code plugin and marketplace, a
  Codex plugin and marketplace, a Gemini CLI extension, `AGENTS.md`, and
  `install.sh` and `install.ps1` for OpenCode, Cursor and GitHub Copilot.
- A GitHub Action that runs `check` in report-only mode and writes SARIF.
- Release files with `SHA256SUMS` and a build provenance attestation.

[0.1.0]: https://github.com/CodeTonight-SA/exposure-window/releases/tag/v0.1.0
