"""Checks on the repository itself: dependency updates, lockfile age and runbooks."""
from __future__ import annotations

import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from ..files import Repo
from ..model import CHECK, NOT_MEASURED, PASS, Finding

STALE_LOCKFILE_DAYS = 30
MAX_LOCKFILES = 25
MANIFESTS = frozenset({
    "package.json", "requirements.txt", "pyproject.toml", "Pipfile", "setup.py", "go.mod", "Cargo.toml",
    "Gemfile", "pom.xml", "build.gradle", "build.gradle.kts", "composer.json", "mix.exs", "pubspec.yaml",
    "Podfile", "Package.swift", "Dockerfile",
})
LOCKFILES = frozenset({
    "package-lock.json", "npm-shrinkwrap.json", "yarn.lock", "pnpm-lock.yaml", "bun.lockb", "bun.lock",
    "poetry.lock", "Pipfile.lock", "uv.lock", "pdm.lock", "Cargo.lock", "go.sum", "Gemfile.lock",
    "composer.lock", "packages.lock.json", "gradle.lockfile", "mix.lock", "pubspec.lock", "Podfile.lock",
    "Package.resolved",
})
DEPENDABOT_FILES = (".github/dependabot.yml", ".github/dependabot.yaml")
RENOVATE_FILES = ("renovate.json", "renovate.json5", ".renovaterc", ".renovaterc.json", ".github/renovate.json",
                  ".github/renovate.json5", ".gitlab/renovate.json")
SLOW_SCHEDULE_RE = re.compile(r"schedule:(weekly|monthly|quarterly|weekends|earlyMondays|monthly)|"
                              r"\b(every weekend|on (monday|tuesday|wednesday|thursday|friday|saturday|sunday)|"
                              r"every month|first day of the month)\b", re.I)
RUNBOOK_DIR_RE = re.compile(r"(^|/)(runbooks?|incident[-_]?response|incidents)/", re.I)
RUNBOOK_NAME_RE = re.compile(r"(^|/)[^/]*(runbook|containment|incident[-_ ]?response)[^/]*$", re.I)
RUNBOOK_SUFFIXES = (".md", ".txt", ".adoc", ".rst")
UNDO_RE = re.compile(r"\b(undo|roll ?back|revert|reverse|re-?enable|lift containment|release from isolation)\b", re.I)


# ---------------------------------------------------------------- dependency updates

def _has_manifests(repo: Repo) -> bool:
    return bool(repo.named(*MANIFESTS)) or bool(repo.with_suffix(".csproj", ".fsproj"))


def _dependabot(repo: Repo, path: str) -> Finding:
    intervals = re.findall(r"^\s*interval\s*:\s*[\"']?(\w+)", repo.text(path) or "", re.M)
    slow = sorted({i.lower() for i in intervals if i.lower() != "daily"})
    if not intervals:
        return Finding("patch.update-bot-slow", CHECK, "Dependabot is configured with no update schedule", path)
    if slow:
        return Finding("patch.update-bot-slow", CHECK, f"Dependabot runs {', '.join(slow)}, not daily", path)
    return Finding("patch.update-bot-daily", PASS, "Dependabot checks for updates daily", path)


def _renovate(repo: Repo, path: str) -> Finding:
    if SLOW_SCHEDULE_RE.search(repo.text(path) or ""):
        return Finding("patch.update-bot-slow", CHECK, "Renovate runs on a weekly or monthly schedule", path)
    return Finding("patch.update-bot-daily", PASS, "Renovate runs without a slow schedule", path)


def _renovate_in_package_json(repo: Repo) -> Optional[str]:
    return next((p for p in repo.named("package.json") if '"renovate"' in (repo.text(p) or "")), None)


def update_bot_findings(repo: Repo) -> List[Finding]:
    if not _has_manifests(repo):
        return []
    files = set(repo.files)
    dependabot = [_dependabot(repo, p) for p in DEPENDABOT_FILES if p in files]
    renovate_paths = [p for p in RENOVATE_FILES if p in files] + [p for p in [_renovate_in_package_json(repo)] if p]
    renovate = [_renovate(repo, p) for p in renovate_paths]
    if dependabot or renovate:
        return dependabot + renovate
    return [Finding("patch.no-update-bot", CHECK, "No Dependabot or Renovate configuration found")]


# ---------------------------------------------------------------- lockfile age

def git_last_change(root: Path, rel: str) -> Optional[datetime]:
    """When git last recorded a change to a file, or None when git cannot say."""
    try:
        out = subprocess.run(["git", "-C", str(root), "log", "-1", "--format=%ct", "--", rel],
                             capture_output=True, text=True, timeout=30, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    stamp = out.stdout.strip()
    return datetime.fromtimestamp(int(stamp), tz=timezone.utc) if stamp.isdigit() else None


def _lockfile_finding(repo: Repo, rel: str, now: datetime) -> Optional[Finding]:
    changed = git_last_change(repo.root, rel)
    if changed is None:
        return None
    days = (now - changed).days
    if days <= STALE_LOCKFILE_DAYS:
        return None
    return Finding("patch.lockfile-stale", CHECK, f"Lockfile unchanged for {days} days", rel,
                   f"last changed {changed.date().isoformat()}")


def lockfile_findings(repo: Repo, now: datetime) -> List[Finding]:
    lockfiles = repo.named(*LOCKFILES)[:MAX_LOCKFILES]
    if not lockfiles:
        return []
    if not repo.is_git:
        return [Finding("patch.lockfile-age-unknown", NOT_MEASURED, "Lockfile age not measured: this is not a git checkout")]
    return [f for f in (_lockfile_finding(repo, rel, now) for rel in lockfiles) if f]


# ---------------------------------------------------------------- runbooks

def runbook_paths(repo: Repo) -> List[str]:
    docs = repo.with_suffix(*RUNBOOK_SUFFIXES)
    return [p for p in docs if RUNBOOK_DIR_RE.search(p) or RUNBOOK_NAME_RE.search(p)]


def runbook_findings(repo: Repo) -> List[Finding]:
    paths = runbook_paths(repo)
    if not paths:
        return [Finding("response.no-runbook", CHECK, "No containment runbook found")]
    without_undo = [p for p in paths if not UNDO_RE.search(repo.text(p) or "")]
    findings = [Finding("response.runbook-no-undo", CHECK, "Runbook has no undo step", p) for p in without_undo]
    with_undo = len(paths) - len(without_undo)
    if with_undo:
        findings.append(Finding("response.runbook-with-undo", PASS, f"{with_undo} runbook(s) include an undo step"))
    return findings


def check_repo(repo: Repo, now: datetime) -> List[Finding]:
    return update_bot_findings(repo) + lockfile_findings(repo, now) + runbook_findings(repo)
