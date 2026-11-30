# Contributing

Thank you for helping. A pull request is welcome for a new check, a better
explanation, a fix, or a source we missed.

## Run the tests

```bash
python3 -m unittest discover -s tests
```

They need Python 3.9 or later and nothing else. The installer tests also run
`bash` and, where it is installed, PowerShell 7 (`pwsh`).

## The rules every change keeps

- **Standard library only**, and Python 3.9 compatibility.
- **Read-only.** A check never changes what it checks. Only
  `exposure_window/edge.py` may import network modules, and only
  `exposure_window/github_source.py` may run `gh`. `tests/test_guards.py`
  fails if either rule breaks.
- **Unknown stays unknown.** A check that cannot prove a pass reports "not
  measured". A finding that might be wrong reports "check", not "fail".
- **Obvious fakes in fixtures and examples:** `example.com`, the documentation
  address ranges, and values that say "fixture" or "example". Never a real
  host name, key or person.
- **Every quotation of Andrew Baker is word for word** and links to its post.
  Run `python3 scripts/verify_quotes.py` after changing one; it needs the
  network.
- **Products are examples of a category**, never endorsements. Name an
  open-source option next to every commercial one.

## Add a check

1. Pick the control it belongs to and give the finding an id such as
   `blast.new-thing`.
2. Add its guidance to `exposure_window/controls.py`: why it matters, what
   "done" looks like, and the next step. `tests/test_guards.py` fails when a
   finding has no guidance.
3. Plant the problem in `tests/fixtures/insecure`, add it to
   `EXPECTED_INSECURE` in `tests/test_checks.py`, and make sure
   `tests/fixtures/clean` stays clean.
4. Describe the check in the table in `README.md`.

## Report a security problem

Do not open a public issue. Follow [SECURITY.md](SECURITY.md).
