# Install in Gemini CLI

This repository is a Gemini CLI extension (`gemini-extension.json` and
`GEMINI.md`) that carries the skill in `skills/exposure-window/`:

```bash
gemini extensions install https://github.com/CodeTonight-SA/exposure-window
```

Gemini CLI asks you to confirm the install. In a script, add `--consent`.
Check it with `gemini extensions list`, then ask Gemini to check a repository
against the six controls.

The extension contains the command line, so the skill needs only Python 3.9
or later.

`gemini extensions validate .` checks a clone. Verified with Gemini CLI 0.60.0.
