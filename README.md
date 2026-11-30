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

## What this kit does not do

- It changes nothing. Every command reads, and none of them fixes, blocks or
  isolates anything. The only file it ever writes is a drill log, and only
  when you ask it to record a drill.
- It does not scan other people's systems. The `edge` command makes the same
  requests a web browser makes, to hosts you name. Name only hosts you run.
- It does not prove that a control works. A pass means the scan found what the
  control needs. The "Done when" test in the playbook is the proof.
- It does not replace a security team, a penetration test or the tools in
  [docs/options.md](docs/options.md). Most of the six controls are
  organisational, so a scan sees only a slice of them.

## Status

Version 0.1.0 is being built in a series of pull requests: the playbook and
reference pages first, then the command-line tool, the AI skill, the installers
and CI.

## Provenance

```text
V>> (the author's signature)
___
With assistance of
  Claude Opus 5.5 (claude-opus-5-5): drafting and code
  DeepSeek V4 Pro, Grok 4.6, Gemini 4 Carbon, Qwen 3.7 Plus: a cross-check of the source reading
```

## Licence

[MIT](LICENSE).
