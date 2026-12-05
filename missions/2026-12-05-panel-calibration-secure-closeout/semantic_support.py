"""Leads-only semantic-support heuristic.

It flags a resolved citation whose text overlaps poorly with a claim, or contains
contradictory indicators. It never approves, rejects, or rewrites a panel verdict.
Term overlap is not proof of semantic support.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

LABEL = "LEAD ONLY — HUMAN/INDEPENDENT REVIEW REQUIRED"
_IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]{2,}")
_STOP = {
    "the", "and", "for", "that", "with", "this", "from", "into", "only", "when",
    "does", "not", "are", "was", "were", "has", "have", "been", "which", "their",
    "there", "where", "what", "will", "would", "should", "could", "also", "than",
}
_OPPOSITES = (
    ("allow", "deny"),
    ("permit", "forbid"),
    ("pass", "fail"),
    ("read", "write"),
    ("admin", "readonly"),
    ("fresh", "stale"),
)


@dataclass
class SemanticSupport:
    claim: str
    citation: str
    matched_terms: list[str] = field(default_factory=list)
    missing_terms: list[str] = field(default_factory=list)
    contradictions: list[str] = field(default_factory=list)
    coverage: float = 0.0
    warning: bool = False
    confidence: str = "low"
    label: str = LABEL
    limitations: str = (
        "Term overlap and simple opposites are heuristics; they do not establish that "
        "the evidence supports the claim. Human/independent review is required."
    )

    @property
    def is_semantic_support_proof(self) -> bool:
        return False


def _terms(text: str) -> list[str]:
    return [
        token.lower()
        for token in _IDENTIFIER.findall(text)
        if token.lower() not in _STOP
    ]


def _stem(token: str) -> str:
    for suffix in ("ing", "ed", "es", "s"):
        if len(token) > len(suffix) + 3 and token.endswith(suffix):
            return token[: -len(suffix)]
    return token


def analyze_semantic_support(claim: str, citation: str, evidence_excerpt: str) -> SemanticSupport:
    claim_terms = _terms(claim)
    evidence_terms = set(_terms(evidence_excerpt))
    claim_stems = {_stem(term) for term in claim_terms}
    evidence_stems = {_stem(term) for term in evidence_terms}
    matched = [term for term in claim_terms if term in evidence_terms]
    missing = [term for term in claim_terms if term not in evidence_terms]
    contradictions = []
    for positive, negative in _OPPOSITES:
        if _stem(positive) in claim_stems and _stem(negative) in evidence_stems:
            contradictions.append(f"claim says {positive!r}; evidence says {negative!r}")
        elif _stem(negative) in claim_stems and _stem(positive) in evidence_stems:
            contradictions.append(f"claim says {negative!r}; evidence says {positive!r}")
    coverage = len(matched) / len(claim_terms) if claim_terms else 0.0
    warning = coverage < 0.34 or bool(contradictions) or not claim_terms
    return SemanticSupport(
        claim=claim,
        citation=citation,
        matched_terms=matched,
        missing_terms=missing,
        contradictions=contradictions,
        coverage=round(coverage, 3),
        warning=warning,
        confidence="heuristic-low" if warning else "heuristic-only",
    )
