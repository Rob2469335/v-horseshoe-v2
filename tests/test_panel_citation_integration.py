"""Integration tests for citation resolution in panel report ingestion."""

from __future__ import annotations

from pathlib import Path

import pytest

from tools.panel_dispatch_contract import ingest_panel_report

ROOT = Path(__file__).resolve().parents[1]


def _report(citation_one: str, citation_two: str) -> str:
    return (
        "## INDEPENDENTLY VERIFIED\n"
        f"- {citation_one} supports the claim.\n\n"
        "## ATTEMPTED BREAKS\n"
        f"- {citation_two} covers the negative path.\n\n"
        "## ASSUMPTIONS CHALLENGED\n- None.\n\n"
        "## COULD NOT VERIFY\n- None.\n\n"
        "## DISAGREEMENTS\n- None.\n"
    )


def _ingest(report_text: str, *, repo_root: Path | None) -> object:
    return ingest_panel_report(
        route="opencode-go/glm-5.3-flash",
        session_id="test-session",
        stage="refutation",
        prompt_text="test prompt",
        report_text=report_text,
        artifacts=(
            "tools/panel_dispatch_contract.py",
            "tests/test_panel_dispatch_contract.py",
        ),
        repo_root=repo_root,
    )


def test_ingest_resolves_real_citations_when_repo_root_supplied() -> None:
    report = _report(
        "`tools/panel_dispatch_contract.py:100`",
        "`tests/test_panel_dispatch_contract.py:45`",
    )
    record = _ingest(report, repo_root=ROOT)
    assert record.report_sha256


def test_ingest_rejects_fabricated_citation_with_repo_root() -> None:
    report = _report(
        "`tools/panel_dispatch_contract.py:999999`",
        "`tests/test_panel_dispatch_contract.py:45`",
    )
    with pytest.raises(ValueError, match="unresolved citations"):
        _ingest(report, repo_root=ROOT)


def test_ingest_without_repo_root_preserves_legacy_behavior() -> None:
    report = _report(
        "`tools/panel_dispatch_contract.py:999999`",
        "`tests/test_panel_dispatch_contract.py:45`",
    )
    record = _ingest(report, repo_root=None)
    assert record.report_sha256
