# Install in Claude Code

This repository is both a Claude Code plugin (`.claude-plugin/plugin.json`)
and a one-plugin marketplace (`.claude-plugin/marketplace.json`), so it
installs straight from GitHub:

```bash
claude plugin marketplace add CodeTonight-SA/exposure-window
claude plugin install exposure-window@exposure-window
```

On Claude Code 2.1.275 or later, one line inside a session does both:

```text
/plugin install exposure-window --marketplace CodeTonight-SA/exposure-window
```

Check it with `claude plugin list`. Then ask Claude to check a repository
against the six controls, or type `/exposure-window`.

The skill runs the bundled command line with Python 3.9 or later, which the
plugin already contains, so there is nothing else to install.

## Try it from a clone

```bash
claude --plugin-dir .
```

`claude plugin validate .` checks the manifests. Verified with Claude Code
2.1.332.
