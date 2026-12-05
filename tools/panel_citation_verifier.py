"""Deterministic citation resolution for panel reports.

This module answers only: does a cited path/line range exist, is it inside an allowed root,
does an optional anchor occur there, and does an optional expected file hash match?
It does NOT establish that the cited text supports the associated claim.

Limits: hash/version checks run only when an expected manifest is supplied (or
``require_hashes=True``); a citation without an anchor cannot prove it is the same version;
additional search roots must be explicitly passed and are containment-checked.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping, Sequence

CITATION_RE = re.compile(
    r"(?<![\w])"
    r"(?P<file>[\w./\\-]+\.\w+)"
    r":(?P<start>\d+)"
    r"(?:-(?P<end>\d+))?"
    r"(?:#(?P<anchor>[^`'\"<>]+))?"
)
CANDIDATE_RE = re.compile(r"(?<![\w])(?P<file>[\w./\\-]+\.\w+):(?P<tail>[^`'\"<>]*)")
_VALID_TAIL = re.compile(r"\d+(?:-\d+)?(?:#[^`'\"<>]+)?")


def _looks_like_file(value: str) -> bool:
    suffix = Path(value).suffix
    stem = Path(value).stem
    return bool(re.fullmatch(r"\.[A-Za-z][A-Za-z0-9]{0,7}", suffix)) and bool(
        re.search(r"[A-Za-z]", stem)
    )


@dataclass(frozen=True)
class Citation:
    path: str
    start: int
    end: int
    anchor: str | None
    raw: str


@dataclass
class ResolvedCitation:
    citation: Citation
    exists: bool
    line_count: int
    excerpt: str | None
    file_sha256: str | None
    issues: list[str] = field(default_factory=list)

    @property
    def resolved(self) -> bool:
        return self.exists and not self.issues


@dataclass
class CitationReport:
    citations: list[ResolvedCitation] = field(default_factory=list)
    malformed: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.malformed and all(item.resolved for item in self.citations)

    @property
    def issues(self) -> list[str]:
        result = list(self.malformed)
        for item in self.citations:
            result.extend(f"{item.citation.raw}: {issue}" for issue in item.issues)
        return result


def parse_citations(text: str) -> tuple[list[Citation], list[str]]:
    citations: list[Citation] = []
    malformed: list[str] = []
    valid_raw: set[str] = set()
    for match in CITATION_RE.finditer(text):
        start = int(match.group("start"))
        end = int(match.group("end") or match.group("start"))
        path = match.group("file").replace("\\", "/")
        if path.startswith("./"):
            path = path[2:]
        if not _looks_like_file(path):
            continue
        citations.append(
            Citation(
                path=path,
                start=start,
                end=end,
                anchor=match.group("anchor"),
                raw=match.group(0),
            )
        )
        valid_raw.add(match.group(0))
    for match in CANDIDATE_RE.finditer(text):
        raw = match.group(0)
        if raw in valid_raw:
            continue
        path = match.group("file").replace("\\", "/")
        if not _looks_like_file(path):
            continue
        tail = match.group("tail")
        if not _VALID_TAIL.fullmatch(tail):
            malformed.append(raw)
    return citations, malformed


def _inside(root: Path, candidate: Path) -> bool:
    try:
        candidate.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


def _lookup_expected_hash(
    expected_hashes: Mapping[str, str] | None, path: str
) -> tuple[str | None, str | None]:
    """Case-insensitive lookup with ambiguity detection (Windows paths)."""

    if not expected_hashes:
        return None, None
    normalized = path.replace("\\", "/")
    if normalized in expected_hashes:
        return expected_hashes[normalized], None
    matches = [
        value
        for key, value in expected_hashes.items()
        if key.replace("\\", "/").casefold() == normalized.casefold()
    ]
    unique = set(matches)
    if len(unique) > 1:
        return None, "ambiguous expected hashes for case-variant paths"
    if len(unique) == 1:
        return matches[0], None
    return None, None


def _resolve_one(
    citation: Citation,
    roots: Sequence[Path],
    *,
    expected_hashes: Mapping[str, str] | None,
    anchors: Mapping[str, str] | None,
    require_hashes: bool = False,
) -> ResolvedCitation:
    issues: list[str] = []
    if citation.start < 1 or citation.end < 1:
        issues.append("line numbers must be >= 1")
    if citation.start > citation.end:
        issues.append("reversed line range")
    relative = Path(citation.path)
    if relative.is_absolute():
        issues.append("absolute path is not allowed")
        return ResolvedCitation(citation, False, 0, None, None, issues)
    if ".." in relative.parts:
        issues.append("path traversal is not allowed")
        return ResolvedCitation(citation, False, 0, None, None, issues)

    path = None
    for root in roots:
        candidate = root / relative
        if _inside(root, candidate) and candidate.is_file():
            path = candidate
            break
    if path is None:
        issues.append("file does not exist in the repository or allowed roots")
        return ResolvedCitation(citation, False, 0, None, None, issues)

    raw = path.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    text = raw.decode("utf-8", errors="replace")
    lines = text.splitlines()
    line_count = len(lines)
    if citation.end > line_count:
        issues.append(f"line range end {citation.end} exceeds file lines {line_count}")
    if citation.start > line_count:
        issues.append(f"line start {citation.start} exceeds file lines {line_count}")
    excerpt = None
    if not issues:
        excerpt = "\n".join(lines[citation.start - 1 : citation.end])
    if expected_hashes:
        expected, hash_issue = _lookup_expected_hash(expected_hashes, citation.path)
        if hash_issue:
            issues.append(hash_issue)
        if expected and expected.lower() != sha.lower():
            issues.append("file hash does not match the expected version")
    elif require_hashes:
        issues.append("no expected hash supplied for this citation")
    anchor = citation.anchor or (anchors or {}).get(citation.raw)
    if anchor:
        haystack = excerpt if excerpt is not None else "\n".join(lines)
        if anchor not in haystack:
            issues.append("evidence anchor does not occur in the cited lines")
    return ResolvedCitation(citation, True, line_count, excerpt, sha, issues)


def verify_citations(
    text: str,
    repo_root: str | Path,
    *,
    roots: Sequence[str | Path] = (),
    expected_hashes: Mapping[str, str] | None = None,
    anchors: Mapping[str, str] | None = None,
    require_hashes: bool = False,
) -> CitationReport:
    """Resolve citations deterministically; do not assess semantic support."""

    citations, malformed = parse_citations(text)
    search_roots = [Path(repo_root), *(Path(root) for root in roots)]
    unique_roots: list[Path] = []
    for root in search_roots:
        resolved = root.resolve()
        if resolved not in unique_roots:
            unique_roots.append(resolved)
    resolved = [
        _resolve_one(
            citation,
            unique_roots,
            expected_hashes=expected_hashes,
            anchors=anchors,
            require_hashes=require_hashes,
        )
        for citation in citations
    ]
    return CitationReport(citations=resolved, malformed=malformed)
