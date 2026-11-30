"""A small secret scan: private keys, AWS keys and hard-coded credentials.

A finding never contains the secret or the line around it. It carries the file,
the line number, the kind of secret and the first 12 hex digits of the secret's
SHA-256 digest, so two reports can be compared without either holding the
secret. For a deeper scan, use a dedicated tool such as Gitleaks.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from itertools import chain
from typing import List, Tuple

from ..files import Repo, line_of
from ..model import CHECK, FAIL, Finding

SECRET_SUFFIXES = (
    ".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx", ".py", ".rb", ".go", ".java", ".kt", ".cs", ".php",
    ".yml", ".yaml", ".json", ".tf", ".tfvars", ".ini", ".cfg", ".conf", ".properties", ".toml", ".xml",
    ".env", ".sh", ".pem", ".key",
)
FRONT_END_DIRS = ("dist/", "build/", "public/", "static/", "assets/", "www/")
FRONT_END_SUFFIXES = (".js", ".mjs", ".cjs")
CREDENTIAL_NAME = r"(?:password|passwd|secret|api[_-]?key|access[_-]?token|auth[_-]?token|client[_-]?secret)"


@dataclass(frozen=True)
class Pattern:
    kind: str
    regex: "re.Pattern[str]"
    group: int


PATTERNS: Tuple[Pattern, ...] = (
    Pattern("private key",
            re.compile(r"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY(?: BLOCK)?-----[\s\S]{0,10000}?-----END (?:[A-Z]+ )?"
                       r"PRIVATE KEY(?: BLOCK)?-----|-----BEGIN (?:[A-Z]+ )?PRIVATE KEY(?: BLOCK)?-----"), 0),
    Pattern("AWS access key id", re.compile(r"\b((?:AKIA|ASIA)[0-9A-Z]{16})\b"), 1),
    Pattern("AWS secret access key",
            re.compile(r"(?i)aws_?secret_?access_?key\s*[=:]\s*[\"']?([A-Za-z0-9/+=]{40})(?![A-Za-z0-9/+=])"), 1),
    Pattern("hard-coded credential",
            re.compile(r"(?i)\b\w*" + CREDENTIAL_NAME + r"\w*\b[\"']?\s*[:=]\s*[\"']([^\"'\s]{8,})[\"']"), 1),
)


def _character_classes(value: str) -> int:
    kinds = (any(c.islower() for c in value), any(c.isupper() for c in value),
             any(c.isdigit() for c in value), any(not c.isalnum() for c in value))
    return sum(kinds)


def plausible_credential(value: str) -> bool:
    """Skip references and placeholders; keep values that look like a real password or key.

    A value that starts with `$`, `{`, `<` or `%` is a reference to something
    else. A real credential mixes at least three kinds of character: lower
    case, upper case, digits and symbols.
    """
    return not value.startswith(("$", "{", "<", "%")) and _character_classes(value) >= 3


def digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:12]


def is_front_end_bundle(path: str) -> bool:
    """A JavaScript file under a folder that usually ships to browsers, such as dist/ or public/."""
    lowered = "/" + path.lower()
    return lowered.endswith(FRONT_END_SUFFIXES) and any(f"/{d}" in lowered for d in FRONT_END_DIRS)


def _matches(path: str, text: str, pattern: Pattern) -> List[Tuple[int, str, str]]:
    found = ((line_of(text, m.start()), m.group(pattern.group)) for m in pattern.regex.finditer(text))
    return [(line, pattern.kind, value) for line, value in found
            if pattern.kind != "hard-coded credential" or plausible_credential(value)]


def _finding(path: str, line: int, kind: str, value: str) -> Finding:
    """A credential in a browser bundle is readable by anyone, so it fails; elsewhere it needs a person to check."""
    credential = kind == "hard-coded credential"
    bundle = credential and is_front_end_bundle(path)
    status = CHECK if credential and not bundle else FAIL
    title = f"Possible {kind} in a front-end bundle" if bundle else f"Possible {kind} in code"
    return Finding("blast.secret-in-code", status, title, f"{path}:{line}", f"sha256:{digest(value)}")


def _file_findings(path: str, text: str) -> List[Finding]:
    """One finding per secret per line. A value matched by two patterns is reported once."""
    seen, findings = set(), []
    for line, kind, value in chain.from_iterable(_matches(path, text, p) for p in PATTERNS):
        if (line, value) not in seen:
            seen.add((line, value))
            findings.append(_finding(path, line, kind, value))
    return findings


def check_secrets(repo: Repo) -> List[Finding]:
    texts = ((p, repo.text(p)) for p in repo.with_suffix(*SECRET_SUFFIXES))
    return list(chain.from_iterable(_file_findings(p, t) for p, t in texts if t))
