"""The files a check reads, and how it reads them.

Inside a git checkout the list comes from git itself (tracked files plus
untracked files that are not ignored), so ignored build output and dependency
folders are skipped the same way git skips them. Outside git, the folder is
walked with a fixed list of dependency and cache folders left out.

Symlinks are never followed, so a check cannot read outside the folder it was
given. Files larger than MAX_BYTES and files that look binary are skipped.
"""
from __future__ import annotations

import fnmatch
import os
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

MAX_BYTES = 2_000_000
SKIP_DIRS = frozenset({
    ".git", "node_modules", ".venv", "venv", "__pycache__", ".terraform", "vendor", "target",
    ".tox", ".mypy_cache", ".pytest_cache", ".gradle", ".idea", ".next",
})
IGNORE_FILE = ".exposure-window-ignore"


def _git_listing(root: Path) -> Optional[List[str]]:
    """Tracked and untracked-but-not-ignored files, or None when root is not in a git work tree."""
    try:
        out = subprocess.run(
            ["git", "-C", str(root), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
            capture_output=True, timeout=60, check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if out.returncode != 0:
        return None
    return sorted({p for p in out.stdout.decode("utf-8", errors="replace").split("\0") if p})


def _walk_dir(root: Path, dirpath: str, filenames: List[str]) -> List[str]:
    base = Path(dirpath).relative_to(root)
    return [(base / name).as_posix() for name in filenames]


def _walk_listing(root: Path) -> List[str]:
    found: List[str] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        found.extend(_walk_dir(root, dirpath, filenames))
    return sorted(found)


def _ignore_patterns(root: Path) -> Tuple[str, ...]:
    path = root / IGNORE_FILE
    if not path.is_file():
        return ()
    lines = (line.strip() for line in path.read_text(encoding="utf-8", errors="replace").splitlines())
    return tuple(line for line in lines if line and not line.startswith("#"))


def _skipped_dir(rel: str) -> bool:
    return any(part in SKIP_DIRS for part in rel.split("/")[:-1])


@dataclass
class Repo:
    """A folder under check: its root, the files to read, and whether it is a git checkout."""

    root: Path
    files: List[str]
    is_git: bool
    _cache: Dict[str, Optional[str]] = field(default_factory=dict, repr=False)

    def text(self, rel: str) -> Optional[str]:
        """A file's text, or None when it is missing, a symlink, too large or binary."""
        if rel not in self._cache:
            self._cache[rel] = self._read(rel)
        return self._cache[rel]

    def _read(self, rel: str) -> Optional[str]:
        path = self.root / rel
        try:
            if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_BYTES:
                return None
            data = path.read_bytes()
        except OSError:
            return None
        if b"\0" in data[:4096]:
            return None
        # Universal newlines, as Python's own text mode reads them: Windows (CRLF) and old Mac
        # (CR) line endings become plain newlines, so no pattern ever sees a carriage return.
        # Each line still ends in exactly one newline, so line numbers stay right.
        return data.decode("utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "\n")

    def with_suffix(self, *suffixes: str) -> List[str]:
        return [f for f in self.files if f.lower().endswith(suffixes)]

    def named(self, *names: str) -> List[str]:
        return [f for f in self.files if f.rsplit("/", 1)[-1] in names]


def load_repo(root: Path) -> Repo:
    """List the files to check under root, honouring .exposure-window-ignore."""
    listing = _git_listing(root)
    is_git = listing is not None
    files = listing if is_git else _walk_listing(root)
    patterns = _ignore_patterns(root)
    kept = [f for f in files if not _skipped_dir(f) and not any(fnmatch.fnmatch(f, p) for p in patterns)]
    return Repo(root=root, files=kept, is_git=is_git)


def line_of(text: str, index: int) -> int:
    """The 1-based line number of a character index."""
    return text.count("\n", 0, index) + 1
