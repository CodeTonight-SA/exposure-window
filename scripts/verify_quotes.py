#!/usr/bin/env python3
"""Check every quotation in this repository's Markdown against Andrew Baker's posts.

The script fetches the three posts the kit quotes and extracts their text. Then
it finds each quoted passage of five or more words in the repository's Markdown
and checks it, word for word, against the source the quotation links to: the
first link of any kind after the quotation in the same paragraph or table row,
or else the last link before it. When that link is not one of his posts, the
quotation is reported as OTHER rather than checked.

It prints one line per quotation:

- OK: the passage is in the post it links to.
- MISSING: the passage is not in that post.
- NO LINK: the paragraph links to no source at all, so nothing says where
  the passage comes from.
- OTHER: the quotation links to a source other than his posts. It is listed,
  but not checked and not counted as a failure.

Exit codes: 0 when every quotation is OK, 1 when any is MISSING or NO LINK,
and 2 when a post cannot be fetched or does not look like the post.

This is a maintainer's check that needs the network. It is not part of the
exposure-window command, which never fetches these pages.
"""
from __future__ import annotations

import html.parser
import re
import sys
import urllib.request
from pathlib import Path
from typing import Optional

POSTS = {
    "p17": "https://andrewbaker.ninja/2026/11/17/artex-ai-cyber-attacks-whats-happening-and-how-to-defend-against-them/",
    "p21": "https://andrewbaker.ninja/2026/11/21/south-africas-cyber-hack-wave-ai-attackers-move-in-minutes-defenders-take-weeks/",
    "p28": "https://andrewbaker.ninja/2026/11/28/artex-is-just-the-beginning-the-next-6-to-12-months-of-autonomous-cyber-attacks/",
}
# A phrase from each post's title, to tell the real post from a consent or error page.
TITLES = {
    "p17": "artex ai cyber attacks",
    "p21": "south africa's cyber hack wave",
    "p28": "artex is just the beginning",
}
USER_AGENT = "exposure-window-quote-check (+https://github.com/CodeTonight-SA/exposure-window)"
MIN_WORDS = 5
SKIP_TAGS = {"script", "style", "noscript", "svg"}
BLOCK_TAGS = {"p", "div", "li", "br", "td", "th", "tr", "ul", "ol", "table", "blockquote",
              "section", "article", "h1", "h2", "h3", "h4", "h5", "h6", "pre", "figcaption"}
QUOTE_RE = re.compile(r'"([^"]*)"|“([^”]*)”')
# Any Markdown link: a reference link such as [text][p28], or an inline link [text](https://...).
LINK_RE = re.compile(r"\]\[([A-Za-z0-9_-]+)\]|\]\((https?://[^)\s]+)\)")
OTHER = "other"
FOLDS = {"’": "'", "‘": "'", "“": '"', "”": '"', " ": " ", " ": " ",
         "‐": "-", "‑": "-", "‒": "-", "–": "-", "—": "-", "−": "-"}


class TextExtractor(html.parser.HTMLParser):
    """Visible text, with a space at block boundaries and none inside inline tags."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in SKIP_TAGS:
            self._skip += 1
        elif tag in BLOCK_TAGS:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in SKIP_TAGS and self._skip:
            self._skip -= 1
        elif tag in BLOCK_TAGS:
            self.parts.append(" ")

    def handle_data(self, data):
        if not self._skip:
            self.parts.append(data)


def normalise(text: str) -> str:
    """Fold typographic quotes, dashes and spaces, then lowercase, so only words matter."""
    folded = "".join(FOLDS.get(ch, ch) for ch in text)
    return re.sub(r"\s+", " ", folded).strip().lower()


def page_text(page: str) -> str:
    extractor = TextExtractor()
    extractor.feed(page)
    return normalise("".join(extractor.parts))


def fetch_post(key: str) -> str:
    """The normalised text of one post; raises ValueError when the page is not the post."""
    request = urllib.request.Request(POSTS[key], headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=30) as response:
        text = page_text(response.read().decode("utf-8", errors="replace"))
    if TITLES[key] not in text:
        raise ValueError(f"{POSTS[key]} did not return the post (its title is missing)")
    return text


def link_key(match: re.Match) -> str:
    """The post a link points to, or OTHER for a link to anything else."""
    if match.group(1):
        return match.group(1) if match.group(1) in POSTS else OTHER
    url = match.group(2)
    return next((key for key, post in POSTS.items() if url.startswith(post)), OTHER)


def attribution(paragraph: str, start: int, end: int) -> Optional[str]:
    """The source a quotation links to: the first link after it, else the last one before it."""
    links = [(m.start(), link_key(m)) for m in LINK_RE.finditer(paragraph)]
    after = [key for pos, key in links if pos >= end]
    before = [key for pos, key in links if pos < start]
    if after:
        return after[0]
    return before[-1] if before else None


def split_block(block: str) -> list[str]:
    """A block's prose lines as one paragraph, then each table row as its own paragraph.

    Table rows are a deliberate special case: a row is the unit a reader sees, so
    a quotation in a row is attributed to a link in that row, never to the next
    row's link. Prose directly above a table, with no blank line, is kept.
    """
    lines = block.splitlines()
    rows = [line for line in lines if line.lstrip().startswith("|")]
    prose = "\n".join(line for line in lines if not line.lstrip().startswith("|"))
    return ([prose] if prose.strip() else []) + rows


def paragraphs(markdown: str) -> list[str]:
    """Prose paragraphs and table rows, with fenced code blocks removed."""
    text = re.sub(r"```.*?```", "\n\n", markdown, flags=re.S)
    parts = [part for block in re.split(r"\n\s*\n", text) for part in split_block(block)]
    return [re.sub(r"\s+", " ", part) for part in parts]


def _passage(match: re.Match) -> str:
    return match.group(1) if match.group(1) is not None else (match.group(2) or "")


def paragraph_quotations(para: str) -> list[tuple[str, Optional[str]]]:
    """(passage, linked post key) for each long-enough quotation in one paragraph."""
    matches = [m for m in QUOTE_RE.finditer(para) if len(_passage(m).split()) >= MIN_WORDS]
    return [(_passage(m), attribution(para, m.start(), m.end())) for m in matches]


def quotations(markdown: str) -> list[tuple[str, Optional[str]]]:
    """(passage, linked post key) for every quotation of MIN_WORDS or more words."""
    return [pair for para in paragraphs(markdown) for pair in paragraph_quotations(para)]


def verdict(passage: str, key: Optional[str], posts: dict) -> str:
    if key is None:
        return "NO LINK"
    if key == OTHER:
        return "OTHER"
    return "OK" if normalise(passage) in posts[key] else "MISSING"


def markdown_files(root: Path) -> list[Path]:
    skip = ("/.git/", "/tests/fixtures/", "/node_modules/")
    return sorted(p for p in root.rglob("*.md") if not any(s in p.as_posix() for s in skip))


def report(root: Path, posts: dict) -> int:
    """Print one line per quotation and return how many were not verified."""
    rows = [(path, passage, key) for path in markdown_files(root)
            for passage, key in quotations(path.read_text(encoding="utf-8"))]
    failures = 0
    for path, passage, key in rows:
        result = verdict(passage, key, posts)
        failures += result not in ("OK", "OTHER")
        print(f"{result:<7} {path.relative_to(root)} [{key or '-'}]: {passage}")
    print(f"{len(rows)} quotation(s) checked, {failures} not verified")
    return failures


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    try:
        posts = {key: fetch_post(key) for key in POSTS}
    except (OSError, ValueError) as exc:
        print(f"could not read a post: {exc}", file=sys.stderr)
        return 2
    return 1 if report(root, posts) else 0


if __name__ == "__main__":
    sys.exit(main())
