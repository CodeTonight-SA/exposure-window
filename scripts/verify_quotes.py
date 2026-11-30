#!/usr/bin/env python3
"""Check every quotation in this repository's Markdown against Andrew Baker's posts.

The script fetches the three posts the kit quotes, extracts their text, and
looks for each double-quoted passage of five or more words from README.md,
PLAYBOOK.md and docs/. It prints OK or MISSING for each quotation.

Exit codes: 0 when every quotation is found, 1 when any is missing, and 2 when
a post cannot be fetched.

This is a maintainer's check that needs the network. It is not part of the
exposure-window command, which never fetches these pages.
"""
from __future__ import annotations

import html.parser
import re
import sys
import urllib.request
from itertools import chain
from pathlib import Path

POSTS = (
    "https://andrewbaker.ninja/2026/11/17/artex-ai-cyber-attacks-whats-happening-and-how-to-defend-against-them/",
    "https://andrewbaker.ninja/2026/11/21/south-africas-cyber-hack-wave-ai-attackers-move-in-minutes-defenders-take-weeks/",
    "https://andrewbaker.ninja/2026/11/28/artex-is-just-the-beginning-the-next-6-to-12-months-of-autonomous-cyber-attacks/",
)
USER_AGENT = "exposure-window-quote-check (+https://github.com/CodeTonight-SA/exposure-window)"
MIN_WORDS = 5
SKIP_TAGS = {"script", "style", "noscript", "svg"}


class _TextExtractor(html.parser.HTMLParser):
    """Collect visible text, skipping scripts and styles."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in SKIP_TAGS:
            self._skip += 1

    def handle_endtag(self, tag):
        if tag in SKIP_TAGS and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if not self._skip:
            self.parts.append(data)


def normalise(text: str) -> str:
    """Fold typographic quotes and whitespace, and lowercase, so only words matter."""
    for curly, straight in (("’", "'"), ("‘", "'"), ("“", '"'), ("”", '"')):
        text = text.replace(curly, straight)
    return re.sub(r"\s+", " ", text).strip().lower()


def fetch_text(url: str) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=30) as response:
        page = response.read().decode("utf-8", errors="replace")
    extractor = _TextExtractor()
    extractor.feed(page)
    return normalise(" ".join(extractor.parts))


def quotations(markdown: str) -> list:
    """Double-quoted passages of MIN_WORDS or more words, outside fenced code blocks."""
    prose = re.sub(r"```.*?```", " ", markdown, flags=re.S)
    prose = re.sub(r"\s+", " ", prose)
    found = (m.group(1) for m in re.finditer(r'"([^"]*)"', prose))
    return [q for q in found if len(q.split()) >= MIN_WORDS]


def markdown_files(root: Path) -> list:
    files = [root / "README.md", root / "PLAYBOOK.md"]
    files += sorted((root / "docs").rglob("*.md"))
    return [f for f in files if f.is_file()]


def file_quotations(root: Path, path: Path) -> list:
    """(relative path, quotation) pairs for one Markdown file."""
    rel = path.relative_to(root)
    return [(rel, q) for q in quotations(path.read_text(encoding="utf-8"))]


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    try:
        corpus = " ".join(fetch_text(url) for url in POSTS)
    except OSError as exc:
        print(f"could not fetch a post: {exc}", file=sys.stderr)
        return 2
    pairs = list(chain.from_iterable(file_quotations(root, p) for p in markdown_files(root)))
    missing = [(rel, q) for rel, q in pairs if normalise(q) not in corpus]
    for rel, quote in pairs:
        print(f"{'MISSING' if (rel, quote) in missing else 'OK     '} {rel}: {quote}")
    print(f"{len(pairs)} quotations, {len(missing)} missing")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
