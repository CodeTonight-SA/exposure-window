#!/usr/bin/env bash
# Install the exposure-window skill into the AI coding tools on this machine.
#
# A dry run by default: it prints what it would do and changes nothing.
# Run it again with --apply to do it. Running it twice changes nothing the
# second time.
#
#   ./install.sh                     # show what would happen
#   ./install.sh --apply             # install for every tool found
#   ./install.sh --apply --only generic,opencode
#
# Targets: claude (Claude Code plugin), codex (Codex plugin), gemini (Gemini
# CLI extension), opencode (skill folder), generic (~/.agents/skills, which
# Cursor and GitHub Copilot also read). Run it from a clone of the repository.
set -euo pipefail

NAME="exposure-window"
REPO="CodeTonight-SA/exposure-window"
REPO_URL="https://github.com/$REPO"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APPLY=0
ONLY=""

usage() {
  sed -n '2,17p' "$0" | sed 's/^# \{0,1\}//'
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --apply) APPLY=1 ;;
    --only) ONLY="${2:-}"; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "install.sh: unknown option: $1" >&2; usage >&2; exit 2 ;;
  esac
  shift
done

if [ ! -f "$HERE/exposure_window/__init__.py" ] || [ ! -f "$HERE/skills/$NAME/SKILL.md" ]; then
  echo "install.sh: run this from a clone of $REPO_URL" >&2
  exit 2
fi

wanted() {
  [ -z "$ONLY" ] && return 0
  case ",$ONLY," in *",$1,"*) return 0 ;; esac
  return 1
}

has() { command -v "$1" >/dev/null 2>&1; }

run() {
  if [ "$APPLY" -eq 1 ]; then
    echo "  running: $*"
    "$@"
  else
    echo "  would run: $*"
  fi
}

# Build the skill folder with its own copy of the package, so it works without the repository.
stage_skill() {
  local stage="$1"
  mkdir -p "$stage/vendor"
  cp -R "$HERE/skills/$NAME/." "$stage/"
  cp -R "$HERE/exposure_window" "$stage/vendor/"
  find "$stage" -name '__pycache__' -type d -prune -exec rm -rf {} +
}

copy_skill() {
  local parent="$1" dest="$1/$NAME" stage
  stage="$(mktemp -d)"
  stage_skill "$stage"
  # Python writes __pycache__ folders when the skill runs; they are not a difference.
  if [ -d "$dest" ] && diff -r -q -x '__pycache__' "$stage" "$dest" >/dev/null 2>&1; then
    echo "  $dest is already up to date"
    rm -rf "$stage"
    return 0
  fi
  if [ "$APPLY" -ne 1 ]; then
    echo "  would copy the skill to $dest"
    rm -rf "$stage"
    return 0
  fi
  mkdir -p "$parent"
  if [ -e "$dest" ]; then
    local backup
    backup="$dest.bak-$(date +%Y%m%d%H%M%S)"
    mv "$dest" "$backup"
    echo "  kept the previous copy as $backup"
  fi
  local tmp_dest="$parent/.$NAME.new.$$"
  cp -R "$stage" "$tmp_dest"
  mv "$tmp_dest" "$dest"
  rm -rf "$stage"
  echo "  copied the skill to $dest"
}

install_claude() {
  echo "Claude Code:"
  if claude plugin list 2>/dev/null | grep -q "$NAME@$NAME"; then
    echo "  the $NAME plugin is already installed"
    return 0
  fi
  if ! claude plugin marketplace list 2>/dev/null | grep -q "$NAME"; then
    run claude plugin marketplace add "$REPO"
  fi
  run claude plugin install "$NAME@$NAME"
}

install_codex() {
  echo "Codex:"
  if ! codex plugin marketplace list 2>/dev/null | grep -q "$NAME"; then
    run codex plugin marketplace add "$REPO_URL"
  fi
  run codex plugin add "$NAME@$NAME"
}

install_gemini() {
  echo "Gemini CLI:"
  if gemini extensions list 2>/dev/null | grep -q "$NAME"; then
    echo "  the $NAME extension is already installed"
    return 0
  fi
  run gemini extensions install "$REPO_URL" --consent
}

[ "$APPLY" -eq 1 ] || echo "Dry run: nothing will change. Run again with --apply to install."
found=0
if wanted claude && has claude; then install_claude; found=1; fi
if wanted codex && has codex; then install_codex; found=1; fi
if wanted gemini && has gemini; then install_gemini; found=1; fi
if wanted opencode && { has opencode || [ -d "$HOME/.config/opencode" ]; }; then
  echo "OpenCode:"
  copy_skill "$HOME/.config/opencode/skills"
  found=1
fi
if wanted generic; then
  echo "Any tool that reads ~/.agents/skills (Cursor and GitHub Copilot among them):"
  copy_skill "$HOME/.agents/skills"
  found=1
fi
[ "$found" -eq 1 ] || echo "No matching tool found. See docs/install/ for manual steps."
