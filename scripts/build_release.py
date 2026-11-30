#!/usr/bin/env python3
"""Build the release files and their checksums, or print a version's release notes.

    python3 scripts/build_release.py --out dist [--tag v0.1.0]
    python3 scripts/build_release.py --notes v0.1.0

--out writes two files into the folder, then SHA256SUMS over every file in it:

- exposure-window-skill-<version>.zip, the skill folder with its own copy of the
  package, for tools that take a skill folder or an upload;
- exposure-window-<version>.tar.gz, the source at HEAD, from git archive.

Build a wheel into the same folder first, and SHA256SUMS covers it too. The zip
is reproducible: entries are sorted and every timestamp is fixed. --tag refuses
a tag that does not match the package version. Standard library only.
"""
import argparse
import hashlib
import re
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from exposure_window import __version__  # noqa: E402

SKILL = ROOT / "skills" / "exposure-window"
PACKAGE = ROOT / "exposure_window"
FIXED_TIME = (1980, 1, 1, 0, 0, 0)
SUMS = "SHA256SUMS"
LINK_DEFINITION_RE = re.compile(r"^\[[^\]]+\]:\s*\S+")


def skill_entries(skill: Path = SKILL, package: Path = PACKAGE):
    """(archive name, source path) for every file the skill zip holds, sorted. Caches are left out."""
    entries = [(p.relative_to(skill).as_posix(), p) for p in skill.rglob("*") if p.is_file()]
    entries += [(f"vendor/{p.relative_to(package.parent).as_posix()}", p) for p in package.rglob("*") if p.is_file()]
    return sorted((name, path) for name, path in entries if "__pycache__" not in name and not name.endswith(".pyc"))


def write_skill_zip(out: Path) -> Path:
    target = out / f"exposure-window-skill-{__version__}.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, path in skill_entries():
            info = zipfile.ZipInfo(f"exposure-window/{name}", date_time=FIXED_TIME)
            info.external_attr = (0o755 if name.endswith("run.py") else 0o644) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, path.read_bytes())
    return target


def write_source_archive(out: Path) -> Path:
    target = out / f"exposure-window-{__version__}.tar.gz"
    subprocess.run(["git", "archive", "--format=tar.gz", f"--prefix=exposure-window-{__version__}/",
                    "-o", str(target), "HEAD"], cwd=ROOT, check=True)
    return target


def write_sums(out: Path) -> Path:
    """SHA256SUMS over this version's files only, so a reused folder cannot slip in an old file."""
    files = sorted(p for p in out.iterdir() if p.is_file() and p.name != SUMS and f"-{__version__}" in p.name)
    lines = [f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in files]
    target = out / SUMS
    target.write_text("".join(lines), encoding="utf-8")
    return target


def notes_for(version: str, changelog: str) -> str:
    """The body of a version's section in CHANGELOG.md, or an empty string when there is none."""
    match = re.search(rf"^## \[{re.escape(version)}\][^\n]*\n(.*?)(?=^## \[|\Z)", changelog, re.M | re.S)
    if not match:
        return ""
    lines = match.group(1).rstrip().splitlines()
    # The link definitions that close the file belong to the whole changelog, not to this release.
    while lines and (not lines[-1].strip() or LINK_DEFINITION_RE.match(lines[-1])):
        lines.pop()
    body = "\n".join(lines).strip()
    return body + "\n" if body else ""


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Build exposure-window release files.")
    parser.add_argument("--out", type=Path, help="folder for the release files")
    parser.add_argument("--tag", help="the git tag being released; must be v<package version>")
    parser.add_argument("--notes", metavar="TAG", help="print the CHANGELOG.md section for TAG and stop")
    args = parser.parse_args(argv)
    if args.notes:
        notes = notes_for(args.notes.removeprefix("v"), (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"))
        if not notes:
            print(f"build_release: CHANGELOG.md has no section for {args.notes}", file=sys.stderr)
            return 2
        sys.stdout.write(notes)
        return 0
    if args.out is None:
        parser.error("give --out or --notes")
    if args.tag and args.tag != f"v{__version__}":
        print(f"build_release: tag {args.tag} does not match the package version {__version__}", file=sys.stderr)
        return 2
    args.out.mkdir(parents=True, exist_ok=True)
    # Every file in the folder is published, so a file without this version (an old build,
    # a stray file) would go out unchecksummed. Refuse the folder instead.
    strays = sorted(p.name for p in args.out.iterdir() if p.is_file() and p.name != SUMS and f"-{__version__}" not in p.name)
    if strays:
        print(f"build_release: {args.out} holds files from another build: {', '.join(strays)}", file=sys.stderr)
        return 2
    for built in (write_skill_zip(args.out), write_source_archive(args.out), write_sums(args.out)):
        print(built)
    return 0


if __name__ == "__main__":
    sys.exit(main())
