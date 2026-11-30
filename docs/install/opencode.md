# Install in OpenCode

OpenCode loads skills from `~/.config/opencode/skills/`, and also from
`~/.agents/skills/` and `~/.claude/skills/`, according to its
[skills documentation](https://opencode.ai/docs/skills/). From a clone of
this repository:

```bash
./install.sh --apply --only opencode
```

That copies the skill, with its own copy of the command line, to
`~/.config/opencode/skills/exposure-window/`. Run without `--apply` first to
see what it would do. A second run changes nothing; a changed copy is
replaced only after the old one is kept as a backup.

On Windows, use `.\install.ps1 -Apply -Only opencode`.
