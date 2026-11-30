#!/usr/bin/env python3
"""Run the exposure-window command from this skill folder, wherever a harness installed it.

The package is looked for in two places: the repository root, when the skill
came with the whole repository (a Claude Code plugin, a Codex plugin or a
Gemini CLI extension), and the `vendor` folder next to this script, when the
installer copied the skill on its own. Usage is the same as `exposure-window`:

    python3 run.py check . --format json
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLACES = (HERE.parent.parent.parent, HERE.parent / "vendor")
INSTALL_HINT = "pipx install git+https://github.com/CodeTonight-SA/exposure-window"


def find_package():
    """The first folder that holds the exposure_window package, or None."""
    return next((place for place in PLACES if (place / "exposure_window" / "__init__.py").is_file()), None)


def main():
    if sys.version_info < (3, 9):
        sys.stderr.write("exposure-window needs Python 3.9 or later.\n")
        return 2
    place = find_package()
    if place is None:
        sys.stderr.write(f"exposure-window: the Python package is not next to this skill. Install it with: {INSTALL_HINT}\n")
        return 2
    sys.path.insert(0, str(place))
    from exposure_window.cli import main as cli_main
    return cli_main()


if __name__ == "__main__":
    sys.exit(main())
