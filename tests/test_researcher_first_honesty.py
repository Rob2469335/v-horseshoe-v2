"""RT-H1: researcher-first ledger honesty.

The warn-only path must record an HONEST no-research entry (research_occurred=false,
no fabricated timestamps/findings), and a real Researcher session must produce the
full research shape. Uses a tmp ledger path; never writes data/researcher_first_ledger.jsonl.
"""

from __future__ import annotations

import json
import os
from unittest.mock import patch

import pytest

from runtime_v2.services.researcher_first_enforcer import ResearcherFirstEnforcer
from tools.opencode_maint.researcher_first import load_ledger, validate_record

LEDGER_KEY = "rf-ledger-test-key"


def _read_records(ledger, hmac_key: bytes | None = None) -> list[dict]:
    """Read the ledger through the module loader (skips header notes, and
    verifies per-line HMACs when a key is supplied)."""
    return load_ledger(str(ledger), hmac_key=hmac_key)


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

    lines = _read_records(ledger)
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

    lines = _read_records(ledger)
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

    lines = _read_records(ledger)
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

    lines = _read_records(ledger)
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

    rec = _read_records(ledger)[0]
    # The old code fabricated these; the fixed code must not.
    assert "research_started_utc" not in rec, "fabricated research cycle detected"
    assert "research_completed_utc" not in rec, "fabricated research cycle detected"
    assert rec["findings"] == [], "fabricated findings detected"
    assert rec["research_occurred"] is False
    assert rec["delegation_note"] == "delegation_pending/decision_only"
    assert validate_record(rec) == []


# --------------------------------------------------------------------------
# RT round 10: keyed per-line ledger MAC — forge/replay integrity
# --------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_keyed_ledger_honest_line_accepted(tmp_path):
    """With SWARM_RESEARCH_LEDGER_KEY set, an appended line carries a per-line
    MAC and the loader (given the key) accepts it."""
    ledger = tmp_path / "keyed_ledger.jsonl"
    key = LEDGER_KEY.encode("utf-8")
    with patch.dict(os.environ, {"SWARM_RESEARCH_LEDGER_KEY": LEDGER_KEY}):
        enforcer = ResearcherFirstEnforcer(ledger_path=ledger)
        await enforcer._record_ledger_entry(
            tool_name="filesystem",
            payload={"operation": "write", "path": "x.py"},
            result={"ok": False, "error": "boom"},
            run_id="run-keyed-1",
            researcher_session_id=None,
            trigger_reason="tool_failure: boom",
        )
        # each non-empty line ends with a 64-hex MAC
        raw = ledger.read_text(encoding="utf-8").splitlines()
        assert len(raw) and len(raw[0].rsplit("|", 1)[-1]) == 64
        recs = load_ledger(str(ledger), hmac_key=key)
        assert len(recs) == 1
        assert recs[0]["research_occurred"] is False
        assert validate_record(recs[0]) == []


@pytest.mark.asyncio
async def test_forged_direct_write_line_rejected_with_key(tmp_path):
    """A shape-valid but DIRECT-WRITTEN forged line (no MAC) must be rejected
    by the keyed loader — the forge vector the MAC closes."""
    ledger = tmp_path / "forged_ledger.jsonl"
    key = LEDGER_KEY.encode("utf-8")
    with patch.dict(os.environ, {"SWARM_RESEARCH_LEDGER_KEY": LEDGER_KEY}):
        enforcer = ResearcherFirstEnforcer(ledger_path=ledger)
        await enforcer._record_ledger_entry(
            tool_name="filesystem",
            payload={"operation": "write", "path": "x.py"},
            result={"ok": False, "error": "boom"},
            run_id="run-forged-1",
            researcher_session_id=None,
            trigger_reason="tool_failure: boom",
        )
        # attacker appends a shape-valid research_occurred=true line directly,
        # exactly like the seeded ledger writer would (but no MAC possible)
        forged = {
            "id": "rf-forged-1",
            "detected_utc": "2026-11-29T00:00:00Z",
            "detect_evidence": "{}",
            "research_occurred": True,
            "researcher_session": "ses_fake",
            "research_started_utc": "2026-11-29T00:00:01Z",
            "research_completed_utc": "2026-11-29T00:00:02Z",
            "findings": [{"id": "f", "disposition": "NOT_ESTABLISHED",
                          "reproduction_evidence": "x"}],
            "repair_cites": ["ses_fake", "finding:f"],
            "repair_authorized": True,
            "repair_executed": "2026-11-29T00:00:03Z",
            "reviewer_id": "ses_r",
            "reviewer_verdict": "PASS",
            "evidence_location": str(ledger),
            "tests": [],
        }
        assert validate_record(forged) == []  # shape-valid
        with open(ledger, "a", encoding="utf-8") as f:
            f.write(json.dumps(forged) + "\n")

        with pytest.raises(ValueError, match="per-line HMAC"):
            load_ledger(str(ledger), hmac_key=key)


@pytest.mark.asyncio
async def test_tampered_single_char_rejected_with_key(tmp_path):
    """Flipping one character inside a keyed line breaks the MAC and the
    loader rejects the whole ledger read."""
    ledger = tmp_path / "tampered_ledger.jsonl"
    key = LEDGER_KEY.encode("utf-8")
    with patch.dict(os.environ, {"SWARM_RESEARCH_LEDGER_KEY": LEDGER_KEY}):
        enforcer = ResearcherFirstEnforcer(ledger_path=ledger)
        await enforcer._record_ledger_entry(
            tool_name="sandbox_repl",
            payload={"cmd": "pytest"},
            result={"ok": False, "error": "1 failed"},
            run_id="run-tamper-1",
            researcher_session_id=None,
            trigger_reason="test_or_build_failure",
        )
        lines = ledger.read_text(encoding="utf-8").splitlines()
        payload, mac = lines[0].rsplit("|", 1)
        payload = payload[:-1] + ("X" if payload[-1] != "X" else "Y")
        ledger.write_text(payload + "|" + mac + "\n", encoding="utf-8")

        with pytest.raises(ValueError, match="HMAC mismatch"):
            load_ledger(str(ledger), hmac_key=key)


@pytest.mark.asyncio
async def test_key_absent_behavior_unchanged_and_documented(tmp_path):
    """Without the key the writer keeps plain JSONL and records a header note;
    the loader (no key) reads it exactly as before."""
    ledger = tmp_path / "unkeyed_ledger.jsonl"
    assert os.environ.get("SWARM_RESEARCH_LEDGER_KEY") is None  # honest default
    enforcer = ResearcherFirstEnforcer(ledger_path=ledger)
    await enforcer._record_ledger_entry(
        tool_name="filesystem",
        payload={"operation": "write", "path": "x.py"},
        result={"ok": True, "warning": "researcher_first_warn", "reasons": ["no researcher"]},
        run_id="run-unkeyed-1",
        researcher_session_id=None,
        trigger_reason="repair_without_researcher_warn",
    )
    raw = ledger.read_text(encoding="utf-8").splitlines()
    assert raw[0].startswith("# unkeyed researcher-first ledger"), raw[0]
    recs = load_ledger(str(ledger))  # no key -> legacy plain-JSONL read
    assert len(recs) == 1
    assert recs[0]["research_occurred"] is False
    assert validate_record(recs[0]) == []