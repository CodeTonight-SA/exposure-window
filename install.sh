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
TARGETS="claude codex gemini opencode generic"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APPLY=0
ONLY=""
STAGE=""
# Backups live outside every skill folder: a copy left beside the skill would load as a second skill.
BACKUP_ROOT="$HOME/.exposure-window/backups"
# Remove only a staging folder this run created; never run rm on an empty or unset path.
trap 'if [ -n "${STAGE:-}" ]; then rm -rf -- "$STAGE"; fi' EXIT

# The help text is the comment block at the top of this file, so the two cannot drift apart.
usage() {
  awk 'NR == 1 { next } /^#/ { sub(/^# ?/, ""); print; next } { exit }' "$0"
}

fail_usage() {
  echo "install.sh: $1" >&2
  exit 2
}

set_only() {
  local list="$1" item
  [ -n "$list" ] || fail_usage "--only needs a comma-separated list of targets: $TARGETS"
  for item in ${list//,/ }; do
    case " $TARGETS " in
      *" $item "*) ;;
      *) fail_usage "unknown target: $item (choose from: $TARGETS)" ;;
    esac
  done
  ONLY="$list"
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --apply) APPLY=1 ;;
    --only=*) set_only "${1#--only=}" ;;
    --only)
      [ "$#" -ge 2 ] || set_only ""
      set_only "$2"
      shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "install.sh: unknown option: $1" >&2; usage >&2; exit 2 ;;
  esac
  shift
done

if [ ! -f "$HERE/exposure_window/__init__.py" ] || [ ! -f "$HERE/skills/$NAME/SKILL.md" ]; then
  fail_usage "run this from a clone of $REPO_URL"
fi

wanted() {
  [ -z "$ONLY" ] && return 0
  case ",$ONLY," in *",$1,"*) return 0 ;; esac
  return 1
}

has() { command -v "$1" >/dev/null 2>&1; }

# A tool's listing is captured before it is searched. Piping it into "grep -q" can kill the
# listing with SIGPIPE when grep stops early, and under pipefail that reads as "not found".
listing() { "$@" 2>/dev/null || true; }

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
  local parent="$1" label="$2" dest="$1/$NAME"
  STAGE="$(mktemp -d)"
  stage_skill "$STAGE"
  # Python writes __pycache__ folders when the skill runs; they are not a difference.
  if [ -d "$dest" ] && diff -r -q -x '__pycache__' "$STAGE" "$dest" >/dev/null 2>&1; then
    echo "  $dest is already up to date"
  elif [ "$APPLY" -ne 1 ]; then
    echo "  would copy the skill to $dest"
  else
    # Copy next to the destination first, so the old copy is moved aside only once the new one is complete.
    mkdir -p "$parent"
    local tmp_dest="$parent/.$NAME.new.$$"
    cp -R "$STAGE" "$tmp_dest"
    if [ -e "$dest" ]; then
      local backup
      mkdir -p "$BACKUP_ROOT"
      backup="$(mktemp -d "$BACKUP_ROOT/$label-$(date +%Y%m%d%H%M%S)-XXXXXX")"
      mv "$dest" "$backup/$NAME"
      echo "  kept the previous copy in $backup"
    fi
    mv "$tmp_dest" "$dest"
    echo "  copied the skill to $dest"
  fi
  rm -rf -- "$STAGE"
  STAGE=""
}

install_claude() {
  echo "Claude Code:"
  case "$(listing claude plugin list)" in
    *"$NAME@$NAME"*) echo "  the $NAME plugin is already installed"; return 0 ;;
  esac
  case "$(listing claude plugin marketplace list)" in
    *"$NAME"*) ;;
    *) run claude plugin marketplace add "$REPO" ;;
  esac
  run claude plugin install "$NAME@$NAME"
}

install_codex() {
  echo "Codex:"
  local row
  row="$(listing codex plugin list | grep "$NAME@$NAME" || true)"
  case "$row" in
    *"not installed"*) ;;
    *installed*) echo "  the $NAME plugin is already installed"; return 0 ;;
  esac
  case "$(listing codex plugin marketplace list)" in
    *"$NAME"*) ;;
    *) run codex plugin marketplace add "$REPO_URL" ;;
  esac
  run codex plugin add "$NAME@$NAME"
}

install_gemini() {
  echo "Gemini CLI:"
  case "$(listing gemini extensions list)" in
    *"$NAME"*) echo "  the $NAME extension is already installed"; return 0 ;;
  esac
  run gemini extensions install "$REPO_URL" --consent
}

[ "$APPLY" -eq 1 ] || echo "Dry run: nothing will change. Run again with --apply to install."
found=0
if wanted claude && has claude; then install_claude; found=1; fi
if wanted codex && has codex; then install_codex; found=1; fi
if wanted gemini && has gemini; then install_gemini; found=1; fi
if wanted opencode && { has opencode || [ -d "$HOME/.config/opencode" ]; }; then
  echo "OpenCode:"
  copy_skill "$HOME/.config/opencode/skills" opencode
  found=1
fi
if wanted generic; then
  echo "Any tool that reads ~/.agents/skills (Cursor and GitHub Copilot among them):"
  copy_skill "$HOME/.agents/skills" generic
  found=1
fi
[ "$found" -eq 1 ] || echo "No matching tool found. See docs/install/ for manual steps."
