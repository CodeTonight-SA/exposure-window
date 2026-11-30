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

## Status

Version 0.1.0 is being built in five pull requests. This one adds the playbook.
The command-line tool, the AI skill, the installers and CI follow in the next
four.

## Provenance

```text
V>>
___
With assistance of
  Claude Opus 5.5 (claude-opus-5-5): drafting and code
  DeepSeek V4 Pro, Grok 4.6, Gemini 4 Carbon, Qwen 3.7 Plus: a cross-check of the source reading
```

## Licence

[MIT](LICENSE).
