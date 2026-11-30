# AGENTS.md

This repository is **exposure-window**: read-only checks, a scorecard and a
six-month plan built on Andrew Baker's public defence advice against
autonomous attack frameworks. Andrew Baker and Capitec have not reviewed or
endorsed it.

## Helping someone use the kit

Follow `skills/exposure-window/SKILL.md`. From the repository root, run the
command line with `python3 -m exposure_window` (Python 3.9 or later, no
dependencies). The rules in that skill apply to you: change nothing, never
probe a host the user does not run, never show a secret, and record "I don't
know" as unknown.

## Changing the kit

- Use the Python standard library only, and keep Python 3.9 compatibility.
- Run `python3 -m unittest discover -s tests` before every commit.
- Only `exposure_window/edge.py` may import network modules, and only
  `exposure_window/github_source.py` may run `gh`. `tests/test_guards.py`
  enforces both.
- Every finding id needs guidance in `exposure_window/controls.py`. The same
  test file fails when one is missing.
- Use obviously fake values in fixtures and examples: `example.com`, the
  documentation address ranges, and values that say "fixture" or "example".
  Never a real host name, key or person.
- Every quotation of Andrew Baker must be word for word and link to its post.
  Run `python3 scripts/verify_quotes.py` after changing any quotation.
- Products named in the docs are examples of a category, never endorsements.
