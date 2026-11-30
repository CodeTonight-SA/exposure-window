# Install in OpenAI Codex

This repository is a Codex plugin (`.codex-plugin/plugin.json`) with its own
marketplace (`.agents/plugins/marketplace.json`):

```bash
codex plugin marketplace add https://github.com/CodeTonight-SA/exposure-window
codex plugin add exposure-window@exposure-window
```

`codex plugin list` shows it as installed. Then ask Codex to check a
repository against the six controls.

The installed plugin contains the command line, so the skill needs only
Python 3.9 or later.

Verified with codex-cli 0.156.1, by adding the marketplace from a local clone
and installing the plugin twice in an empty `CODEX_HOME`. The second install
changed nothing.
