"""Tests for the leads-only semantic-support heuristic."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "missions" / "2026-12-05-panel-calibration-secure-closeout"))

from semantic_support import LABEL, analyze_semantic_support  # noqa: E402


def test_related_evidence_is_lead_only_not_approval() -> None:
    result = analyze_semantic_support(
        "authorize denies admin actions",
        "service.py:10",
        "def authorize(role): return role == 'admin'",
    )
    assert result.matched_terms
    assert result.label == LABEL
    assert result.is_semantic_support_proof is False


def test_keyword_overlap_can_be_misleading() -> None:
    result = analyze_semantic_support(
        "authentication is enforced for every request",
        "logging.py:4",
        "logging authentication failures is enabled",
    )
    assert result.matched_terms
    assert result.missing_terms
    assert result.warning
    assert result.is_semantic_support_proof is False


def test_unrelated_citation_warns() -> None:
    result = analyze_semantic_support(
        "the permission check denies writes",
        "docs.py:2",
        "the weather forecast is sunny",
    )
    assert result.warning
    assert result.coverage == 0.0


def test_opposite_indicator_warns() -> None:
    result = analyze_semantic_support(
        "the code must deny access",
        "auth.py:8",
        "the code allows access for everyone",
    )
    assert result.contradictions
    assert result.warning


def test_empty_claim_is_not_approved() -> None:
    result = analyze_semantic_support("", "x.py:1", "anything")
    assert result.warning
    assert result.label == LABEL
