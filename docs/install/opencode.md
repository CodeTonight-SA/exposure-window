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
see what it would do. A second run changes nothing. A copy you changed is
replaced only after it is moved to `~/.exposure-window/backups/`, outside
every skill folder, so no tool loads the old copy as a second skill. Old
copies stay there until you delete them.

On Windows, use `.\install.ps1 -Apply -Only opencode`.
