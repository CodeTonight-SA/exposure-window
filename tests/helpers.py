"""Shared test helpers: copy a fixture into a temporary git repository with controlled dates."""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = Path(__file__).resolve().parent / "fixtures"
HAS_GIT = shutil.which("git") is not None

# The fake values planted in tests/fixtures/insecure. No report may ever contain one of them.
# They live in the fixtures folder, which `.exposure-window-ignore` keeps out of a self-check.
PLANTED_SECRETS = tuple(
    line.strip() for line in (FIXTURES / "planted-secrets.txt").read_text(encoding="utf-8").splitlines()
    if line.strip() and not line.startswith("#")
)


def now_utc() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


def drill_log(now: datetime, containment_days: Optional[int], restore_days: Optional[int]) -> str:
    """A drill log with one containment and one restore drill, the given number of days ago."""
    rows = ["date,kind,system,minutes,result,notes"]
    if containment_days is not None:
        rows.append(f"{(now - timedelta(days=containment_days)).date().isoformat()},containment,payments seal-off,12,pass,")
    if restore_days is not None:
        rows.append(f"{(now - timedelta(days=restore_days)).date().isoformat()},restore,payments database,95,pass,")
    return "\n".join(rows) + "\n"


def _git(root: Path, env: dict, *args: str) -> None:
    subprocess.run(["git", "-C", str(root), *args], env=env, check=True, capture_output=True)


def commit_all(root: Path, when: datetime) -> None:
    """Make root a git repository with one commit dated `when`, isolated from any user git config."""
    stamp = when.strftime("%Y-%m-%dT%H:%M:%S+0000")
    empty_config = root.parent / "empty.gitconfig"
    empty_config.write_text("", encoding="utf-8")
    env = dict(os.environ, GIT_CONFIG_GLOBAL=str(empty_config), GIT_CONFIG_NOSYSTEM="1",
               GIT_AUTHOR_NAME="Fixture", GIT_AUTHOR_EMAIL="fixture@example.com", GIT_AUTHOR_DATE=stamp,
               GIT_COMMITTER_NAME="Fixture", GIT_COMMITTER_EMAIL="fixture@example.com", GIT_COMMITTER_DATE=stamp)
    _git(root, env, "init", "-q")
    _git(root, env, "add", "-A")
    _git(root, env, "-c", "commit.gpgsign=false", "commit", "-q", "-m", "fixture")


def fixture_repo(name: str, now: datetime, commit_age_days: Optional[int] = None,
                 drills: Optional[str] = None) -> Tuple[tempfile.TemporaryDirectory, Path]:
    """A temporary copy of tests/fixtures/<name>, optionally with a drill log and a dated git commit.

    The caller keeps the returned TemporaryDirectory alive and cleans it up.
    """
    holder = tempfile.TemporaryDirectory()
    root = Path(holder.name) / name
    shutil.copytree(FIXTURES / name, root)
    if drills is not None:
        (root / "exposure-window-drills.csv").write_text(drills, encoding="utf-8")
    if commit_age_days is not None and HAS_GIT:
        commit_all(root, now - timedelta(days=commit_age_days))
    return holder, root
