"""RT-H1: researcher-first ledger honesty.

The warn-only path must record an HONEST no-research entry (research_occurred=false,
no fabricated timestamps/findings), and a real Researcher session must produce the
full research shape. Uses a tmp ledger path; never writes data/researcher_first_ledger.jsonl.
"""

from __future__ import annotations

import json

import pytest

from runtime_v2.services.researcher_first_enforcer import ResearcherFirstEnforcer
from tools.opencode_maint.researcher_first import validate_record


@pytest.mark.asyncio
async def test_no_researcher_entry_is_honest(tmp_path):
    """(1) Warn-only (no Researcher) -> research_occurred=false, no research_started_utc, findings empty."""
    ledger = tmp_path / "researcher_first_ledger.jsonl"
    enforcer = ResearcherFirstEnforcer(ledger_path=ledger)

    await enforcer._record_ledger_entry(
        tool_name="filesystem",
        payload={"operation": "write", "path": "x.py"},
        result={"ok": True, "warning": "researcher_first_warn", "reasons": ["no researcher"]},
        run_id="run-h1-1",
        researcher_session_id=None,
        trigger_reason="repair_without_researcher_warn",
    )

    lines = [json.loads(l) for l in ledger.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(lines) == 1
    rec = lines[0]
    assert rec["research_occurred"] is False
    assert "research_started_utc" not in rec
    assert "research_completed_utc" not in rec
    assert "researcher_session" not in rec
    assert rec["findings"] == []
    assert rec["repair_cites"] == []
    assert rec["detect_evidence"]  # kept
    assert rec["id"]
    assert rec["detected_utc"]
    # Schema-valid under the false shape.
    assert validate_record(rec) == []


@pytest.mark.asyncio
async def test_real_researcher_entry_has_full_shape(tmp_path):
    """(2) A session CONFIRMED by the session store -> research_occurred=true,
    findings non-empty, timestamps present."""
    ledger = tmp_path / "researcher_first_ledger.jsonl"
    enforcer = ResearcherFirstEnforcer(ledger_path=ledger)
    enforcer.confirm_researcher_session("researcher-run-h1-2-abc")

    await enforcer._record_ledger_entry(
        tool_name="sandbox_repl",
        payload={"cmd": "pytest"},
        result={"ok": False, "error": "1 failed"},
        run_id="run-h1-2",
        researcher_session_id="researcher-run-h1-2-abc",
        trigger_reason="test_or_build_failure",
    )

    lines = [json.loads(l) for l in ledger.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(lines) == 1
    rec = lines[0]
    assert rec["research_occurred"] is True
    assert rec["researcher_session"] == "researcher-run-h1-2-abc"
    assert rec["research_started_utc"]
    assert rec["research_completed_utc"]
    assert rec["findings"]  # non-empty
    assert rec["findings"][0]["disposition"] == "NOT_ESTABLISHED"
    assert rec["repair_cites"] == ["researcher-run-h1-2-abc"]
    assert validate_record(rec) == []


@pytest.mark.asyncio
async def test_revert_then_pass_old_code_fabricates(tmp_path):
    """(3) Revert-then-pass: the old code path wrote research_started_utc + a
    fabricated NOT_ESTABLISHED finding for the no-researcher warn; this test
    detects exactly that fabrication (fails on the old code, passes now)."""
    ledger = tmp_path / "researcher_first_ledger.jsonl"
    enforcer = ResearcherFirstEnforcer(ledger_path=ledger)

    await enforcer._record_ledger_entry(
        tool_name="filesystem",
        payload={"operation": "write", "path": "y.py"},
        result={"ok": True, "warning": "researcher_first_warn", "reasons": ["no researcher"]},
        run_id="run-h1-3",
        researcher_session_id="none",  # literal marker the old warn path passed
        trigger_reason="repair_without_researcher_warn",
    )

    lines = [json.loads(l) for l in ledger.read_text(encoding="utf-8").splitlines() if l.strip()]
    rec = lines[0]
    # The old code fabricated: research_started_utc, completed, and a finding.
    assert "research_started_utc" not in rec, "fabricated research cycle detected"
    assert "research_completed_utc" not in rec, "fabricated research cycle detected"
    assert rec["findings"] == [], "fabricated findings detected"
    assert rec["research_occurred"] is False
    assert validate_record(rec) == []


def test_validate_record_rejects_false_shape_with_research_fields():
    """Schema-level strictness: a research_occurred=false record carrying research
    fields or findings is invalid."""
    bad = {
        "id": "rf-x",
        "detected_utc": "2026-11-29T00:00:00Z",
        "detect_evidence": "{}",
        "research_occurred": False,
        "research_started_utc": "2026-11-29T00:00:01Z",
        "findings": [{"id": "f", "disposition": "NOT_ESTABLISHED", "reproduction_evidence": "x"}],
        "repair_cites": [],
    }
    errs = validate_record(bad)
    assert any("research_occurred=false" in e for e in errs)


@pytest.mark.asyncio
async def test_decision_only_delegation_is_honest_false(tmp_path):
    """(RT-H1 round 6) An LLM 'delegate' decision WITHOUT a real confirmed
    session must be recorded research_occurred=false with a
    delegation_pending/decision_only note and findings=[] — never fabricated
    timestamps or NOT_ESTABLISHED findings."""
    ledger = tmp_path / "researcher_first_ledger.jsonl"
    enforcer = ResearcherFirstEnforcer(ledger_path=ledger)

    # _delegate_researcher fabricates `researcher-{run_id}-{hex}` when the LLM
    # decides to delegate but no real session was created/confirmed. Recording
    # that synthetic id must produce the honest false shape.
    synthetic = "researcher-run-h1-4-abc12345"
    await enforcer._record_ledger_entry(
        tool_name="filesystem",
        payload={"operation": "write", "path": "x.py"},
        result={"ok": False, "error": "boom"},
        run_id="run-h1-4",
        researcher_session_id=synthetic,
        trigger_reason="tool_failure: boom",
    )

    lines = [json.loads(l) for l in ledger.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(lines) == 1
    rec = lines[0]
    assert rec["research_occurred"] is False
    assert "research_started_utc" not in rec
    assert "research_completed_utc" not in rec
    assert "researcher_session" not in rec
    assert rec["findings"] == []
    assert rec["repair_cites"] == []
    assert rec["delegation_note"] == "delegation_pending/decision_only"
    assert validate_record(rec) == []


@pytest.mark.asyncio
async def test_revert_then_pass_decision_only_not_fabricated(tmp_path):
    """Revert-then-pass: the pre-fix `_record_ledger_entry` treated any truthy
    researcher_session_id (including the synthetic delegation id) as
    research_occurred=true and wrote fabricated started/completed timestamps
    plus a NOT_ESTABLISHED finding. This test fails on that code and passes
    only when unconfirmed sessions record the honest false shape."""
    ledger = tmp_path / "researcher_first_ledger.jsonl"
    enforcer = ResearcherFirstEnforcer(ledger_path=ledger)

    synthetic = "researcher-run-h1-5-abc12345"
    await enforcer._record_ledger_entry(
        tool_name="sandbox_repl",
        payload={"cmd": "pytest"},
        result={"ok": False, "error": "1 failed"},
        run_id="run-h1-5",
        researcher_session_id=synthetic,
        trigger_reason="test_or_build_failure",
    )

    rec = [json.loads(l) for l in ledger.read_text(encoding="utf-8").splitlines() if l.strip()][0]
    # The old code fabricated these; the fixed code must not.
    assert "research_started_utc" not in rec, "fabricated research cycle detected"
    assert "research_completed_utc" not in rec, "fabricated research cycle detected"
    assert rec["findings"] == [], "fabricated findings detected"
    assert rec["research_occurred"] is False
    assert rec["delegation_note"] == "delegation_pending/decision_only"
    assert validate_record(rec) == []