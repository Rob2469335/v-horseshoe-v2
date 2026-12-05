"""Reviewer-correlation trip-wire.

Warns when reviewers appear to agree without independent justification. It is a textual
similarity heuristic, not a statistical independence test. A warning routes the reports to
human/reviewer inspection; it never rejects or overrides a panel result.

Limits: only bullet claims are inspected; prose claims are invisible. Similarity is a
non-parametric text ratio, not evidence of shared training or statistical dependence.
Thresholds 0.50/0.90 are heuristic; pairs in the middle are recorded but not warned. A
refutation is recorded separately and does not erase other warnings. Report hashes/route
IDs are preserved by the caller, not embedded here.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher

SECTIONS = (
    "INDEPENDENTLY VERIFIED",
    "ATTEMPTED BREAKS",
    "ASSUMPTIONS CHALLENGED",
    "COULD NOT VERIFY",
    "DISAGREEMENTS",
)
_EMPTY_WORDS = {"none", "n/a", "na", "nothing", "no notes", "not established", "no"}
_REFUTE_RE = re.compile(
    r"\b(refute|refuted|refutation|disagree|disagreement|contradict|contradicts|"
    r"wrong|unsupported|not supported|challenge|challenged)\b",
    re.IGNORECASE,
)
_CITATION_RE = re.compile(r"[\w./\\-]+\.\w+:\d+")


@dataclass(frozen=True)
class Report:
    name: str
    text: str


@dataclass
class TripwireResult:
    warning: bool
    reasons: list[str] = field(default_factory=list)
    pairwise_similarity: list[tuple[str, str, float]] = field(default_factory=list)
    shared_unsupported_claims: list[str] = field(default_factory=list)
    independent_pairs: list[tuple[str, str]] = field(default_factory=list)
    refutations: list[str] = field(default_factory=list)

    @property
    def verdict(self) -> str:
        return "WARN" if self.warning else "NO_WARNING"


def _sections(text: str) -> dict[str, str]:
    bodies = {section: [] for section in SECTIONS}
    current: str | None = None
    for line in text.splitlines():
        stripped = line.strip()
        heading = next(
            (section for section in SECTIONS if stripped == f"## {section}"), None
        )
        if heading:
            current = heading
            continue
        if current:
            bodies[current].append(line)
    return {section: "\n".join(lines).strip() for section, lines in bodies.items()}


def _citation_files(text: str) -> set[str]:
    files = set()
    for citation in _CITATION_RE.findall(text):
        files.add(citation.rsplit(":", 1)[0].replace("\\", "/"))
    return files


def _verdict(text: str) -> str:
    line_match = re.search(
        r"(?im)^\s*(?:\*\*)?(?:overall|verdict)\s*:?\s*(?:\*\*)?\s*:?\s*"
        r"(?:\*\*)?\s*(PASS|FAIL)\b",
        text,
    )
    if line_match:
        return line_match.group(1).upper()
    return "NOT_ESTABLISHED"


def _normalize(text: str) -> str:
    text = re.sub(r"`[^`]*`", " ", text.lower())
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    return " ".join(text.split())


def _words(text: str) -> list[str]:
    return [word for word in _normalize(text).split() if word]


def _meaningful(body: str) -> bool:
    words = [word for word in _words(body) if word not in _EMPTY_WORDS]
    return len(words) >= 3


def _claims(text: str) -> set[str]:
    claims = set()
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith(("-", "*")):
            claim = re.sub(r"\s+", " ", stripped.lstrip("-* ").strip().lower())
            if claim and len(claim.split()) >= 2:
                claims.add(claim)
    return claims


def detect_correlation(reports: list[Report]) -> TripwireResult:
    """Return a warning plus reasons; never rejects the reports."""

    result = TripwireResult(warning=False)
    sections = {report.name: _sections(report.text) for report in reports}
    verdicts = {report.name: _verdict(report.text) for report in reports}
    normalized = {report.name: " ".join(_words(report.text)) for report in reports}

    citation_files = {
        report.name: _citation_files(report.text) for report in reports
    }
    all_pass = bool(reports) and all(v == "PASS" for v in verdicts.values())
    notes_empty = all(
        not _meaningful(sections[name]["COULD NOT VERIFY"])
        and not _meaningful(sections[name]["DISAGREEMENTS"])
        for name in sections
    )
    if all_pass and notes_empty:
        names_for_check = list(citation_files)
        independent = bool(names_for_check) and all(
            citation_files[left]
            and citation_files[right]
            and citation_files[left] != citation_files[right]
            for i, left in enumerate(names_for_check)
            for right in names_for_check[i + 1 :]
        )
        if not independent:
            result.warning = True
            result.reasons.append("all PASS with no meaningful notes")

    names = [report.name for report in reports]
    for i, left in enumerate(names):
        for right in names[i + 1 :]:
            ratio = SequenceMatcher(
                None, normalized[left], normalized[right]
            ).ratio()
            result.pairwise_similarity.append((left, right, round(ratio, 3)))
            if verdicts[left] not in {"PASS", "FAIL"} or verdicts[right] not in {
                "PASS",
                "FAIL",
            }:
                continue
            independent_evidence = (
                bool(citation_files[left])
                and bool(citation_files[right])
                and citation_files[left] != citation_files[right]
            )
            if ratio >= 0.90 and verdicts[left] == verdicts[right]:
                if independent_evidence:
                    result.independent_pairs.append((left, right))
                    result.reasons.append(
                        f"same conclusion with different files: {left}/{right}"
                    )
                else:
                    result.warning = True
                    result.reasons.append(
                        f"near-identical reports: {left}/{right} similarity {ratio:.2f}"
                    )
            elif (
                ratio < 0.50
                and verdicts[left] == verdicts[right]
                and independent_evidence
            ):
                result.independent_pairs.append((left, right))

    claim_counts: dict[str, list[str]] = {}
    for report in reports:
        for claim in _claims(report.text):
            if not _CITATION_RE.search(claim):
                claim_counts.setdefault(claim, []).append(report.name)
    shared = [
        claim
        for claim, owners in claim_counts.items()
        if len(set(owners)) >= 2
    ]
    if shared:
        result.warning = True
        result.shared_unsupported_claims = sorted(shared)
        result.reasons.append("shared unsupported claim repeated by >=2 reviewers")

    for name, body in sections.items():
        if _REFUTE_RE.search(body.get("DISAGREEMENTS", "")):
            result.refutations.append(name)
    if result.refutations:
        # A genuine refutation is recorded; it does not erase near-identical or shared-
        # unsupported-claim warnings. It only avoids adding a consensus warning of its own.
        result.reasons.append(
            "refutation/challenge recorded by: " + ", ".join(result.refutations)
        )

    if result.independent_pairs and not result.warning:
        result.reasons.append(
            "same conclusion with different citations/evidence (not flagged)"
        )
    return result
