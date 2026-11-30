# Install in other tools

## Cursor and GitHub Copilot

Both read personal skills from `~/.agents/skills/`, according to their own
documentation: Cursor's [Agent Skills](https://cursor.com/docs/skills) page,
and GitHub's [agent skills documentation](https://docs.github.com/en/copilot/concepts/agents/about-agent-skills),
which also names `~/.copilot/skills`. From a clone of this repository:

```bash
./install.sh --apply --only generic
```

That copies the skill, with its own copy of the command line, to
`~/.agents/skills/exposure-window/`. On Windows, use
`.\install.ps1 -Apply -Only generic`.

## Any tool that reads AGENTS.md

Open this repository in the tool. Its `AGENTS.md` points the assistant at the
skill and at the command line, `python3 -m exposure_window`.

## Claude Desktop, claude.ai and other chat apps with no shell

These cannot run the command line. Paste or upload
`skills/exposure-window/SKILL.md` and ask for the check. The skill then runs
in interview-only mode: it asks the questions, records "I don't know" as
unknown, and builds the scorecard from your answers.

## Without any AI tool

```bash
python3 -m exposure_window check .
```

The command line needs only Python 3.9 or later.
