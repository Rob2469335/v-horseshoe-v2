"""Unit tests for tools/opencode-maint/research_gate/research_gate.py.

Covers the fail-closed guardrails from the accepted Option A design plus the
addendum-hardened operator-token bindings AND the PREFLIGHT-FIRST platform rule:

1. RESEARCH->AUTHORIZED skip refused (nothing written)
2. AUTHORIZED without evidence/sota refused
3. RECONCILED with nonexistent artifact refused
4. ANY prior tamper -> next transition refused
5. rewritten record -> verify_chain fails
6. EXECUTING without in-chain AUTHORIZED refused
7. VERIFIED without EXECUTING+artifacts refused
8. exception with valid one-shot token recorded AND consumed;
   without token / wrong token / unreasoned refused
9. token replay (second use) refused; cross-mission/op/scope/evidence-sha/expiry
   rejections; concurrent double-use -> exactly one success
10. PREFLIGHT-FIRST: RESEARCH->RECONCILED refuses without a valid preflight
    verdict artifact in evidence (ready/probes/ran_at); tampered (stale sha) ->
    refused; ready:false still accepted and the boundary fields recorded.
Plus a happy-path PLAN..VERIFIED end-to-end and CLI exit codes + JSON validity.
"""
import json
import os
import sys
import threading

import pytest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "tools" / "opencode-maint")
)
import research_gate.research_gate as rg  # noqa: E402

STATE_MACHINE = rg.STATE_MACHINE

PREFLIGHT_JSON = "preflight.json"

GATE_KEY = "research-gate-test-key"


@pytest.fixture(autouse=True)
def _gate_key_fixture(monkeypatch):
    """The gate is KEYED (RT round 10): every test pins SWARM_GATE_KEY and the
    module-level key; subprocess children inherit it from the environment."""
    monkeypatch.setenv(rg._GATE_KEY_ENV, GATE_KEY)
    rg._set_gate_key(GATE_KEY)
    yield
    rg._set_gate_key(None)


# --------------------------------------------------------------------------
# helpers — every RECONCILED evidence list includes a preflight verdict at
# tmp_path/PREFLIGHT_JSON (created by _preflight_file); tokens bind to the
# full evidence set (evidence artifact + preflight verdict).
# --------------------------------------------------------------------------
def _future_expires(days: int = 1) -> str:
    return (datetime.now(timezone.utc) + timedelta(days=days)).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )


def _make_token(path: Path, mission: str, op: str, evidence_entries: list[dict],
                scope: str | None = None, expires: str | None = None,
                mission_override: str | None = None,
                op_override: str | None = None) -> Path:
    token = rg.mint_token(
        mission=mission_override if mission_override is not None else mission,
        op=op_override if op_override is not None else op,
        scope=scope if scope is not None else op,
        evidence_hash=rg.evidence_hash(evidence_entries),
        expires_utc=expires if expires is not None else _future_expires(),
    )
    path.write_text(json.dumps(token), encoding="utf-8")
    return path


def _evidence_file(tmp_path: Path, name: str = "artifact.txt", content: str = "data") -> Path:
    p = tmp_path / name
    p.write_text(content, encoding="utf-8")
    return p


def _preflight_file(tmp_path: Path, name: str = PREFLIGHT_JSON,
                    ready: bool = True) -> Path:
    """A valid capability_preflight verdict artifact (ready/probes/ran_at)."""
    p = tmp_path / name
    p.write_text(json.dumps({
        "ready": ready,
        "probes": [
            {"name": "workspace_rw", "required": True,
             "result": "PASS" if ready else "FAIL",
             "evidence": "probe"},
        ],
        "ran_at": "2026-11-29T00:00:00Z",
    }), encoding="utf-8")
    return p


def _evidence_args(tmp_path: Path, *extra: Path) -> list[str]:
    """Evidence CLI args: any extra artifacts plus the preflight verdict."""
    args = [f"{p}:artifact" for p in extra]
    args.append(f"{tmp_path / PREFLIGHT_JSON}:preflight")
    return args


def _entries(tmp_path: Path, *extra: Path) -> list[dict]:
    """Token-facing evidence entries for the full evidence set."""
    return rg._evidence_entries([str(p) for p in (*extra, tmp_path / PREFLIGHT_JSON)])


def _open_mission(tmp_path: Path, journal: Path, mission: str, op: str,
                  monkeypatch, ready: bool = True) -> Path:
    """MISSION_CREATED -> PREFLIGHTED (with a valid preflight verdict)."""
    monkeypatch.setenv("RESEARCH_GATE_JOURNAL", str(journal))
    pf = _preflight_file(tmp_path, ready=ready)
    ok, rec = rg.transition(mission, op, "MISSION_CREATED")
    assert ok, rec
    ok, rec = rg.transition(mission, op, "PREFLIGHTED",
                            evidence_paths=[f"{pf}:preflight"])
    assert ok, rec
    assert rec["phase"] == "PREFLIGHTED"
    return pf


def _build_to_reconciled(tmp_path: Path, journal: Path, mission: str, op: str,
                         monkeypatch, evidence: list[Path], ready: bool = True):
    """MISSION_CREATED -> PREFLIGHTED -> PLAN -> RESEARCH -> RECONCILED."""
    _open_mission(tmp_path, journal, mission, op, monkeypatch, ready=ready)
    ok, rec = rg.transition(mission, op, "PLAN")
    assert ok, rec
    ok, rec = rg.transition(mission, op, "RESEARCH")
    assert ok, rec
    ok, rec = rg.transition(
        mission, op, "RECONCILED",
        evidence_paths=_evidence_args(tmp_path, *evidence),
        sota_refs=[("AGENTS.md 3.7.4-3.7.6", "https://example.com/sota")])
    assert ok, rec
    return _entries(tmp_path, *evidence)


def _authorize(tmp_path, journal, mission, op, evidence, entries,
               token_name="token.json", reason=None):
    token = _make_token(tmp_path / token_name, mission, op, entries)
    return rg.transition(
        mission, op, "AUTHORIZED",
        evidence_paths=_evidence_args(tmp_path, evidence),
        sota_refs=[("AGENTS.md 3.7.4-3.7.6", "https://example.com/sota")],
        token_path=str(token),
        reason=reason)


# --------------------------------------------------------------------------
# guardrail tests
# --------------------------------------------------------------------------
def test_1_research_to_authorized_skip_refused_nothing_written(tmp_path, monkeypatch):
    journal = tmp_path / "j.jsonl"
    monkeypatch.setenv("RESEARCH_GATE_JOURNAL", str(journal))
    mission, op = "m1", "op1"
    ok, rec = rg.transition(mission, op, "MISSION_CREATED")
    assert ok
    ok, rec = rg.transition(mission, op, "PREFLIGHTED",
                            evidence_paths=[f"{_preflight_file(tmp_path)}:preflight"])
    assert ok
    ok, rec = rg.transition(mission, op, "PLAN")
    assert ok
    ok, rec = rg.transition(mission, op, "RESEARCH")
    assert ok
    evidence = _evidence_file(tmp_path)
    entries = _entries(tmp_path, evidence)

    before = journal.read_bytes() if journal.exists() else b""
    ok, payload = rg.transition(
        mission, op, "AUTHORIZED",
        evidence_paths=_evidence_args(tmp_path, evidence),
        sota_refs=[("T", "https://example.com")],
        token_path=str(_make_token(tmp_path / "token.json", mission, op, entries)))
    assert ok is False
    assert "requires an in-chain RECONCILED record" in payload["error"]
    # nothing written: journal unchanged AND token not consumed
    assert journal.read_bytes() == before
    assert (tmp_path / "token.json").exists()


def test_2_authorized_without_evidence_or_sota_refused(tmp_path, monkeypatch):
    journal = tmp_path / "j.jsonl"
    monkeypatch.setenv("RESEARCH_GATE_JOURNAL", str(journal))
    mission, op = "m2", "op2"
    evidence = _evidence_file(tmp_path)
    entries = _build_to_reconciled(tmp_path, journal, mission, op, monkeypatch,
                                   [evidence])
    token = _make_token(tmp_path / "token.json", mission, op, entries)
    ok, payload = rg.transition(mission, op, "AUTHORIZED", token_path=str(token))
    assert ok is False
    assert "evidence artifact" in payload["error"] or "sota" in payload["error"]
    assert token.exists()  # rejected BEFORE consumption


def test_3_reconciled_with_nonexistent_artifact_refused(tmp_path, monkeypatch):
    journal = tmp_path / "j.jsonl"
    monkeypatch.setenv("RESEARCH_GATE_JOURNAL", str(journal))
    mission, op = "m3", "op3"
    ok, _ = rg.transition(mission, op, "MISSION_CREATED")
    assert ok
    ok, _ = rg.transition(mission, op, "PREFLIGHTED",
                          evidence_paths=[f"{_preflight_file(tmp_path)}:preflight"])
    assert ok
    ok, _ = rg.transition(mission, op, "PLAN")
    assert ok
    ok, _ = rg.transition(mission, op, "RESEARCH")
    assert ok
    missing = tmp_path / "does-not-exist.md"
    ok, payload = rg.transition(mission, op, "RECONCILED",
                                evidence_paths=[f"{missing}:a"],
                                sota_refs=[("T", "https://example.com")])
    assert ok is False
    assert "does not exist" in payload["error"]
    assert not journal.exists() or len(journal.read_text().splitlines()) == 4


def test_4a_prior_tamper_next_transition_refused(tmp_path, monkeypatch):
    journal = tmp_path / "j.jsonl"
    monkeypatch.setenv("RESEARCH_GATE_JOURNAL", str(journal))
    mission, op = "m4", "op4"
    evidence = _evidence_file(tmp_path)
    _build_to_reconciled(tmp_path, journal, mission, op, monkeypatch, [evidence])
    # tamper: change the first record's words in place (no hash fix)
    lines = journal.read_text(encoding="utf-8").splitlines()
    first = json.loads(lines[0])
    first["phase"] = "PWNED"
    lines[0] = json.dumps(first)
    journal.write_text("\n".join(lines) + "\n", encoding="utf-8")

    entries = _entries(tmp_path, evidence)
    token = _make_token(tmp_path / "token.json", mission, op, entries)
    before = journal.read_bytes()
    ok, payload = _authorize(tmp_path, journal, mission, op, evidence, entries)
    assert ok is False
    assert "prior journal invalid" in payload["error"]
    assert journal.read_bytes() == before
    assert token.exists()


def test_4b_rewritten_record_verify_chain_fails(tmp_path, monkeypatch):
    journal = tmp_path / "j.jsonl"
    monkeypatch.setenv("RESEARCH_GATE_JOURNAL", str(journal))
    mission, op = "m4b", "op4b"
    _build_to_reconciled(tmp_path, journal, mission, op, monkeypatch,
                         [_evidence_file(tmp_path, "b.txt")])
    ok, _ = rg.verify_chain(journal)
    assert ok
    # rewrite the RESEARCH record content without fixing its hash
    lines = journal.read_text(encoding="utf-8").splitlines()
    second = json.loads(lines[1])
    second["actor"] = "attacker"
    lines[1] = json.dumps(second)
    journal.write_text("\n".join(lines) + "\n", encoding="utf-8")
    ok, errors = rg.verify_chain(journal)
    assert ok is False
    assert any("record_hash" in e for e in errors)


def test_5_executing_without_in_chain_authorized_refused(tmp_path, monkeypatch):
    journal = tmp_path / "j.jsonl"
    monkeypatch.setenv("RESEARCH_GATE_JOURNAL", str(journal))
    mission, op = "m5", "op5"
    evidence = _evidence_file(tmp_path)
    _build_to_reconciled(tmp_path, journal, mission, op, monkeypatch, [evidence])
    before = journal.read_bytes()
    ok, payload = rg.transition(mission, op, "EXECUTING",
                                evidence_paths=_evidence_args(tmp_path, evidence))
    assert ok is False
    assert "requires an in-chain AUTHORIZED record" in payload["error"]
    assert journal.read_bytes() == before


def test_6_verified_without_executing_or_artifacts_refused(tmp_path, monkeypatch):
    journal = tmp_path / "j.jsonl"
    monkeypatch.setenv("RESEARCH_GATE_JOURNAL", str(journal))
    mission, op = "m6", "op6"
    evidence = _evidence_file(tmp_path)
    entries = _build_to_reconciled(tmp_path, journal, mission, op, monkeypatch,
                                   [evidence])
    ok, _ = _authorize(tmp_path, journal, mission, op, evidence, entries)
    assert ok
    assert not (tmp_path / "token.json").exists()  # consumed

    # (a) VERIFIED while last record is AUTHORIZED (no EXECUTING)
    ok, payload = rg.transition(mission, op, "VERIFIED",
                                verification_paths=[f"{_evidence_file(tmp_path, 'v.txt')}:v"])
    assert ok is False
    assert "requires an in-chain EXECUTING record" in payload["error"]

    # (b) EXECUTING needs a FRESH one-shot token (AUTHORIZED's was consumed);
    #     a missing token refuses, then a valid one permits execution
    ok, payload = rg.transition(mission, op, "EXECUTING",
                                evidence_paths=_evidence_args(tmp_path, evidence))
    assert ok is False
    assert "token" in payload["error"]

    exec_token = _make_token(tmp_path / "exec-token.json", mission, op, entries)
    ok, rec = rg.transition(mission, op, "EXECUTING",
                            evidence_paths=_evidence_args(tmp_path, evidence),
                            token_path=str(exec_token))
    assert ok, rec
    assert not exec_token.exists()  # one-shot: consumed at EXECUTING too

    # VERIFIED without verification artifacts
    ok, payload = rg.transition(mission, op, "VERIFIED")
    assert ok is False
    assert "VERIFIED requires >=1 verification artifact" in payload["error"]

    # (c) VERIFIED with artifact -> terminal
    ok, rec = rg.transition(mission, op, "VERIFIED",
                            verification_paths=[f"{_evidence_file(tmp_path, 'v2.txt')}:v"])
    assert ok
    assert rec["phase"] == "VERIFIED"
    ok, payload = rg.transition(mission, op, "PLAN")
    assert ok is False
    assert "terminal" in payload["error"]


def test_7_exception_path_token_and_reason_required(tmp_path, monkeypatch):
    journal = tmp_path / "j.jsonl"
    monkeypatch.setenv("RESEARCH_GATE_JOURNAL", str(journal))
    mission, op = "m7", "op7"
    evidence = _evidence_file(tmp_path)
    _build_to_reconciled(tmp_path, journal, mission, op, monkeypatch, [evidence])
    entries = _entries(tmp_path, evidence)

    # (a) exception WITHOUT token -> refused, nothing written
    before = journal.read_bytes()
    ok, payload = rg.transition(mission, op, "AUTHORIZED",
                                evidence_paths=_evidence_args(tmp_path, evidence),
                                sota_refs=[("T", "https://example.com")],
                                reason="operator exception: skip re-verify")
    assert ok is False
    assert "operator token required" in payload["error"]
    assert journal.read_bytes() == before

    # (b) exception with WRONG token (cross-mission) -> refused
    token = _make_token(tmp_path / "token.json", mission, op, entries,
                        mission_override="other-mission")
    ok, payload = rg.transition(mission, op, "AUTHORIZED",
                                evidence_paths=_evidence_args(tmp_path, evidence),
                                sota_refs=[("T", "https://example.com")],
                                token_path=str(token),
                                reason="operator exception")
    assert ok is False
    assert "token bound to mission" in payload["error"]
    assert token.exists()  # not consumed on refusal

    # (c) exception UNREASONED -> refused
    token2 = _make_token(tmp_path / "token2.json", mission, op, entries)
    ok, payload = rg.transition(mission, op, "AUTHORIZED",
                                evidence_paths=_evidence_args(tmp_path, evidence),
                                sota_refs=[("T", "https://example.com")],
                                token_path=str(token2),
                                reason="   ")
    assert ok is False
    assert "reason" in payload["error"]

    # (d) exception with VALID token + reason -> recorded AND consumed
    token3 = _make_token(tmp_path / "token3.json", mission, op, entries)
    expected_sha = rg._sha256_hex(
        rg._canon(json.loads(token3.read_text(encoding="utf-8"))).encode()
    )
    ok, rec = rg.transition(mission, op, "AUTHORIZED",
                            evidence_paths=_evidence_args(tmp_path, evidence),
                            sota_refs=[("T", "https://example.com")],
                            token_path=str(token3),
                            reason="operator exception: full evidence present")
    assert ok, rec
    assert rec["exception"]["reason"] == "operator exception: full evidence present"
    assert rec["exception"]["token_sha256"] == expected_sha
    assert rec["authority"] is None
    assert not token3.exists()  # consumed


def test_8_token_replay_and_binding_refusals(tmp_path, monkeypatch):
    journal = tmp_path / "j.jsonl"
    monkeypatch.setenv("RESEARCH_GATE_JOURNAL", str(journal))
    mission, op = "m8", "op8"
    evidence = _evidence_file(tmp_path)
    entries = _build_to_reconciled(tmp_path, journal, mission, op, monkeypatch,
                                   [evidence])

    # success consumes the token
    token = _make_token(tmp_path / "token.json", mission, op, entries)
    ok, rec = rg.transition(mission, op, "AUTHORIZED",
                            evidence_paths=_evidence_args(tmp_path, evidence),
                            sota_refs=[("T", "https://example.com")],
                            token_path=str(token))
    assert ok, rec
    assert not token.exists()
    # replay -> refused: either the chain no longer permits a second AUTHORIZED
    # (sequencing refusal) or the consumed token file is gone; token file is
    # definitively absent so the second use is impossible either way
    ok, payload = rg.transition(mission, op, "AUTHORIZED",
                                evidence_paths=_evidence_args(tmp_path, evidence),
                                sota_refs=[("T", "https://example.com")],
                                token_path=str(token))
    assert ok is False
    assert not token.exists()
    assert "AUTHORIZED" in payload["error"]

    # cross-operation token refused (fresh journal, preflighted then PLAN..)
    journal2 = tmp_path / "j2.jsonl"
    monkeypatch.setenv("RESEARCH_GATE_JOURNAL", str(journal2))
    mission2, op2 = "m8b", "op8b"
    for ph in ("MISSION_CREATED", "PREFLIGHTED"):
        ok, _ = rg.transition(mission2, op2, ph,
                              **({"evidence_paths": [f"{_preflight_file(tmp_path, 'preflight2.json')}:preflight"]}
                                 if ph == "PREFLIGHTED" else {}))
        assert ok
    ev2 = _evidence_file(tmp_path, "e2.txt")
    for ph in ("PLAN", "RESEARCH"):
        ok, _ = rg.transition(mission2, op2, ph)
        assert ok
    ok, _ = rg.transition(mission2, op2, "RECONCILED",
                          evidence_paths=[f"{ev2}:a", f"{tmp_path / 'preflight2.json'}:preflight"],
                          sota_refs=[("T", "https://example.com")])
    assert ok
    entries2 = rg._evidence_entries([str(ev2), str(tmp_path / "preflight2.json")])
    t2 = _make_token(tmp_path / "t2.json", mission2, op2, entries2,
                     op_override="other-op")
    ok, payload = rg.transition(mission2, op2, "AUTHORIZED",
                                evidence_paths=[f"{ev2}:a", f"{tmp_path / 'preflight2.json'}:preflight"],
                                sota_refs=[("T", "https://example.com")],
                                token_path=str(t2))
    assert ok is False
    assert "operation" in payload["error"]

    # stale evidence_hash: token minted against DIFFERENT artifact content
    ev3 = _evidence_file(tmp_path, "e3.txt", content="data-changed")
    t3 = _make_token(tmp_path / "t3.json", mission2, op2,
                     rg._evidence_entries([str(ev3), str(tmp_path / "preflight2.json")]))
    ok, payload = rg.transition(mission2, op2, "AUTHORIZED",
                                evidence_paths=[f"{ev2}:a", f"{tmp_path / 'preflight2.json'}:preflight"],
                                sota_refs=[("T", "https://example.com")],
                                token_path=str(t3))
    assert ok is False
    assert "evidence_hash" in payload["error"]

    # expired token refused
    t4 = _make_token(tmp_path / "t4.json", mission2, op2, entries2,
                     expires=(datetime.now(timezone.utc) - timedelta(minutes=1)).strftime(
                         "%Y-%m-%dT%H:%M:%SZ"))
    ok, payload = rg.transition(mission2, op2, "AUTHORIZED",
                                evidence_paths=[f"{ev2}:a", f"{tmp_path / 'preflight2.json'}:preflight"],
                                sota_refs=[("T", "https://example.com")],
                                token_path=str(t4))
    assert ok is False
    assert "expired" in payload["error"]

    # changed scope refused
    t5 = _make_token(tmp_path / "t5.json", mission2, op2, entries2, scope="different-scope")
    ok, payload = rg.transition(mission2, op2, "AUTHORIZED",
                                evidence_paths=[f"{ev2}:a", f"{tmp_path / 'preflight2.json'}:preflight"],
                                sota_refs=[("T", "https://example.com")],
                                token_path=str(t5))
    assert ok is False
    assert "scope" in payload["error"]


def test_9_executing_rejects_changed_proposal_without_new_token(tmp_path, monkeypatch):
    journal = tmp_path / "j.jsonl"
    monkeypatch.setenv("RESEARCH_GATE_JOURNAL", str(journal))
    mission, op = "m9", "op9"
    evidence = _evidence_file(tmp_path, "e.txt", content="v1")
    entries = _build_to_reconciled(tmp_path, journal, mission, op, monkeypatch,
                                   [evidence])
    ok, _ = _authorize(tmp_path, journal, mission, op, evidence, entries)
    assert ok
    # proposal change: artifact content mutated after AUTHORIZED
    evidence.write_text("v2-CHANGED", encoding="utf-8")
    ok, payload = rg.transition(mission, op, "EXECUTING",
                                evidence_paths=_evidence_args(tmp_path, evidence))
    assert ok is False
    assert "evidence changed" in payload["error"]
    # unchanged proposal -> ok (with a fresh EXECUTING token)
    evidence.write_text("v1", encoding="utf-8")
    exec_token = _make_token(tmp_path / "exec-token.json", mission, op, entries)
    ok, rec = rg.transition(mission, op, "EXECUTING",
                            evidence_paths=_evidence_args(tmp_path, evidence),
                            token_path=str(exec_token))
    assert ok, rec


def test_10_concurrent_double_use_exactly_one_success(tmp_path, monkeypatch):
    journal = tmp_path / "j.jsonl"
    monkeypatch.setenv("RESEARCH_GATE_JOURNAL", str(journal))
    mission, op = "m10", "op10"
    evidence = _evidence_file(tmp_path)
    entries = _build_to_reconciled(tmp_path, journal, mission, op, monkeypatch,
                                   [evidence])
    token = _make_token(tmp_path / "token.json", mission, op, entries)

    results = []
    barrier = threading.Barrier(2)

    def worker():
        barrier.wait()
        ok, payload = rg.transition(mission, op, "AUTHORIZED",
                                    evidence_paths=_evidence_args(tmp_path, evidence),
                                    sota_refs=[("T", "https://example.com")],
                                    token_path=str(token))
        results.append((ok, payload))

    threads = [threading.Thread(target=worker) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    oks = [r for r in results if r[0]]
    assert len(oks) == 1, f"expected exactly one success, got {results}"
    assert not token.exists()


# --------------------------------------------------------------------------
# PREFLIGHT-FIRST (operator platform rule, correction 1: literally first)
# --------------------------------------------------------------------------
def test_12a_fresh_journal_first_record_plan_refused(tmp_path, monkeypatch):
    """Fresh journal: PLAN as the first record is refused — nothing written."""
    journal = tmp_path / "j.jsonl"
    monkeypatch.setenv("RESEARCH_GATE_JOURNAL", str(journal))
    mission, op = "m12a", "op12a"
    ok, payload = rg.transition(mission, op, "PLAN")
    assert ok is False
    assert "requires an in-chain PREFLIGHTED record" in payload["error"]
    assert not journal.exists() or journal.read_bytes() == b""


def test_12b_first_record_preflighted_then_plan_ok(tmp_path, monkeypatch):
    """MISSION_CREATED -> PREFLIGHTED (valid artifact) -> PLAN works."""
    journal = tmp_path / "j.jsonl"
    monkeypatch.setenv("RESEARCH_GATE_JOURNAL", str(journal))
    mission, op = "m12b", "op12b"
    ok, rec = rg.transition(mission, op, "MISSION_CREATED")
    assert ok and rec["phase"] == "MISSION_CREATED"
    pf = _preflight_file(tmp_path)
    ok, rec = rg.transition(mission, op, "PREFLIGHTED",
                            evidence_paths=[f"{pf}:preflight"])
    assert ok and rec["phase"] == "PREFLIGHTED"
    # the preflight artifact sha is recorded as evidence
    assert any(e["path"] == str(pf) and e["sha256"] for e in rec["evidence"])
    ok, rec = rg.transition(mission, op, "PLAN")
    assert ok and rec["phase"] == "PLAN"
    ok, errors = rg.verify_chain(journal)
    assert ok, errors


def test_12c_research_without_in_chain_preflighted_refused(tmp_path, monkeypatch):
    """A journal that reached PLAN without PREFLIGHTED cannot reach RESEARCH."""
    journal = tmp_path / "j.jsonl"
    monkeypatch.setenv("RESEARCH_GATE_JOURNAL", str(journal))
    mission, op = "m12c", "op12c"
    ok, _ = rg.transition(mission, op, "MISSION_CREATED")
    assert ok
    before = journal.read_bytes()
    ok, payload = rg.transition(mission, op, "RESEARCH")
    assert ok is False
    assert "PLAN" in payload["error"]  # RESEARCH requires in-chain PLAN
    assert journal.read_bytes() == before


def test_12d_resume_without_preflighted_refused_and_flagged(tmp_path, monkeypatch):
    """Resume scenario: a journal showing activity (PLAN..AUTHORIZED) without a
    PREFLIGHTED record must refuse EVERY further transition AND verify_chain must
    flag it. Because the missing record breaks the hash chain, remediation cannot
    be retrofitted; the mission must be opened fresh (fail-closed)."""
    journal = tmp_path / "j.jsonl"
    monkeypatch.setenv("RESEARCH_GATE_JOURNAL", str(journal))
    mission, op = "m12d", "op12d"

    # build a REAL journal first (preflighted), then strip the PREFLIGHTED
    # record in place to simulate a resumed journal that lost it
    evidence = _evidence_file(tmp_path)
    _build_to_reconciled(tmp_path, journal, mission, op, monkeypatch, [evidence])
    lines = journal.read_text(encoding="utf-8").splitlines()
    kept = [json.loads(ln) for ln in lines if json.loads(ln)["phase"] != "PREFLIGHTED"]
    # splice out the PREFLIGHTED record: the chain now breaks (prev mismatch),
    # exactly the corrupted-resume condition the rule protects
    journal.write_text("\n".join(json.dumps(r) for r in kept) + "\n", encoding="utf-8")

    # verify_chain flags the missing PREFLIGHTED record
    ok, errors = rg.verify_chain(journal)
    assert ok is False
    assert any("PREFLIGHTED" in e for e in errors)

    # every further transition is refused (nothing written), including the
    # exception path — a broken hash chain can never be silently repaired
    n_before = journal.read_bytes()
    entries = _entries(tmp_path, evidence)
    token = _make_token(tmp_path / "remedy-token.json", mission, op, entries)
    for attempt in [
        lambda: rg.transition(mission, op, "EXECUTING",
                              evidence_paths=_evidence_args(tmp_path, evidence)),
        lambda: rg.transition(mission, op, "PREFLIGHTED",
                              evidence_paths=_evidence_args(tmp_path, evidence),
                              token_path=str(token),
                              reason="operator attempts repair"),
    ]:
        ok, payload = attempt()
        assert ok is False, payload
        assert "prior journal invalid" in payload["error"]
    assert journal.read_bytes() == n_before
    assert token.exists()

    # remediation is a FRESH mission (new journal), which works
    journal2 = tmp_path / "j2.jsonl"
    monkeypatch.setenv("RESEARCH_GATE_JOURNAL", str(journal2))
    ok, _ = rg.transition(mission, op, "MISSION_CREATED")
    assert ok
    pf2 = _preflight_file(tmp_path, name="preflight-fresh.json")
    ok, rec = rg.transition(mission, op, "PREFLIGHTED",
                            evidence_paths=[f"{pf2}:preflight"])
    assert ok, rec
    ok, rec = rg.transition(mission, op, "PLAN")
    assert ok and rec["phase"] == "PLAN"


def test_12e_preflighted_with_malformed_or_absent_artifact_refused(tmp_path, monkeypatch):
    journal = tmp_path / "j.jsonl"
    monkeypatch.setenv("RESEARCH_GATE_JOURNAL", str(journal))
    mission, op = "m12e", "op12e"
    ok, _ = rg.transition(mission, op, "MISSION_CREATED")
    assert ok

    # (a) absent artifact path
    before = journal.read_bytes()
    ok, payload = rg.transition(mission, op, "PREFLIGHTED",
                                evidence_paths=[f"{tmp_path / 'missing.json'}:preflight"])
    assert ok is False
    assert "does not exist" in payload["error"]
    assert journal.read_bytes() == before

    # (b) malformed verdict (not JSON with ready/probes/ran_at)
    bad = tmp_path / "bad-preflight.json"
    bad.write_text('{"ready": "not-a-bool"}', encoding="utf-8")
    ok, payload = rg.transition(mission, op, "PREFLIGHTED",
                                evidence_paths=[f"{bad}:preflight"])
    assert ok is False
    assert "PREFLIGHT verdict" in payload["error"]
    assert journal.read_bytes() == before

    # (c) no preflight artifact among the evidence
    evidence = _evidence_file(tmp_path)
    ok, payload = rg.transition(mission, op, "PREFLIGHTED",
                                evidence_paths=[f"{evidence}:a"])
    assert ok is False
    assert "PREFLIGHT verdict" in payload["error"]


def test_12f_preflighted_ready_false_records_boundary_and_plan_proceeds(tmp_path, monkeypatch):
    """ready:false preflight is ACCEPTED; the boundary is recorded and PLAN may
    proceed (research-only) — the gate records the missing prerequisites."""
    journal = tmp_path / "j.jsonl"
    monkeypatch.setenv("RESEARCH_GATE_JOURNAL", str(journal))
    mission, op = "m12f", "op12f"
    ok, _ = rg.transition(mission, op, "MISSION_CREATED")
    assert ok
    pf = _preflight_file(tmp_path, ready=False)
    ok, rec = rg.transition(mission, op, "PREFLIGHTED",
                            evidence_paths=[f"{pf}:preflight"])
    assert ok, rec
    assert "preflight ready=False" in rec["reconciliation"]["notes"]
    assert "workspace_rw" in rec["reconciliation"]["notes"]  # boundary recorded
    ok, rec = rg.transition(mission, op, "PLAN")
    assert ok and rec["phase"] == "PLAN"


# --------------------------------------------------------------------------
# happy path + CLI
# --------------------------------------------------------------------------
def test_happy_path_plan_to_verified(monkeypatch):
    import tempfile

    with tempfile.TemporaryDirectory() as d:
        tmp_path = Path(d)
        journal = tmp_path / "mission" / "gate" / "journal.jsonl"
        monkeypatch.setenv("RESEARCH_GATE_JOURNAL", str(journal))
        mission, op = "happy", "op-happy"
        evidence = _evidence_file(tmp_path, "evidence.md", content="evidence-body")
        verification = _evidence_file(tmp_path, "verify.md", content="verify-body")

        ok, rec = rg.transition(mission, op, "MISSION_CREATED")
        assert ok and rec["phase"] == "MISSION_CREATED"
        pf = _preflight_file(tmp_path)
        ok, rec = rg.transition(mission, op, "PREFLIGHTED",
                                evidence_paths=[f"{pf}:preflight"])
        assert ok and rec["phase"] == "PREFLIGHTED"
        ok, rec = rg.transition(mission, op, "PLAN")
        assert ok and rec["phase"] == "PLAN"
        ok, rec = rg.transition(mission, op, "RESEARCH")
        assert ok and rec["phase"] == "RESEARCH"
        ok, rec = rg.transition(mission, op, "RECONCILED",
                                evidence_paths=_evidence_args(tmp_path, evidence),
                                sota_refs=[("AGENTS.md 3.7.4-3.7.6",
                                            "https://example.com/repo-authority")])
        assert ok and rec["phase"] == "RECONCILED"
        assert len(rec["evidence"]) == 2  # artifact + preflight
        assert rec["evidence"][0]["sha256"]

        entries = _entries(tmp_path, evidence)
        token = _make_token(tmp_path / "token.json", mission, op, entries)
        ok, rec = rg.transition(mission, op, "AUTHORIZED",
                                evidence_paths=_evidence_args(tmp_path, evidence),
                                sota_refs=[("AGENTS.md 3.7.4-3.7.6",
                                            "https://example.com/repo-authority")],
                                token_path=str(token))
        assert ok and rec["phase"] == "AUTHORIZED"
        assert rec["authority"]["scope"] == op
        assert rec["authority"]["token_sha256"]
        assert not token.exists()

        exec_token = _make_token(tmp_path / "exec-token.json", mission, op, entries)
        ok, rec = rg.transition(mission, op, "EXECUTING",
                                evidence_paths=_evidence_args(tmp_path, evidence),
                                token_path=str(exec_token))
        assert ok and rec["phase"] == "EXECUTING"

        ok, rec = rg.transition(mission, op, "VERIFIED",
                                verification_paths=[f"{verification}:final"])
        assert ok and rec["phase"] == "VERIFIED"
        assert rec["reconciliation"]["labels"] == ["PROVEN"]

        # chain verifies end-to-end
        ok, errors = rg.verify_chain(journal)
        assert ok, errors


def test_cli_exit_codes_and_json(monkeypatch, capsys):
    import tempfile, subprocess  # noqa: F401

    from tests.conftest import _REAL_POPEN
    from unittest.mock import patch

    with tempfile.TemporaryDirectory() as d:
        tmp_path = Path(d)
        journal = tmp_path / "cli" / "gate" / "journal.jsonl"
        monkeypatch.setenv("RESEARCH_GATE_JOURNAL", str(journal))
        mission, op = "cli-m", "cli-op"
        evidence = _evidence_file(tmp_path, "e.txt", content="cli")
        pf = _preflight_file(tmp_path)
        verify_art = _evidence_file(tmp_path, "v.txt", content="cli-v")

        # happy path through the CLI interpreter
        script = Path(rg.__file__)
        env = {**os.environ, "RESEARCH_GATE_JOURNAL": str(journal),
               "USERNAME": "cli-tester"}
        with patch("subprocess.Popen", new=_REAL_POPEN):
            def run_cli(*args):
                return subprocess.run(
                    [sys.executable, str(script), "--mission", mission, "--op", op, *args],
                    capture_output=True, text=True, env=env, timeout=60, cwd=str(tmp_path))

            for phase in ["MISSION_CREATED", "PREFLIGHTED", "PLAN", "RESEARCH"]:
                if phase == "PREFLIGHTED":
                    p = run_cli("--phase", phase,
                                "--evidence", f"{pf}:preflight")
                else:
                    p = run_cli("--phase", phase)
                assert p.returncode == 0, p.stderr
                payload = json.loads(p.stdout)
                assert payload["ok"] is True and payload["record"]["phase"] == phase

            p = run_cli("--phase", "RECONCILED",
                        "--evidence", f"{evidence}:cli-ev",
                        "--evidence", f"{pf}:preflight",
                        "--sota", "Repo Authority:https://example.com/auth")
            assert p.returncode == 0, p.stderr
            payload = json.loads(p.stdout)
            assert payload["ok"] is True

            # refusal path in CLI: EXECUTING before AUTHORIZED -> exit 1
            p = run_cli("--phase", "EXECUTING",
                        "--evidence", f"{evidence}:cli-ev",
                        "--evidence", f"{pf}:preflight")
            assert p.returncode == 1
            payload = json.loads(p.stdout)
            assert payload["ok"] is False
            assert "AUTHORIZED" in payload["error"]

            # authorize with a real token file (stand-in for operator minting)
            entries = rg._evidence_entries([str(evidence), str(pf)])
            token = _make_token(tmp_path / "cli-token.json", mission, op, entries)
            p = run_cli("--phase", "AUTHORIZED",
                        "--evidence", f"{evidence}:cli-ev",
                        "--evidence", f"{pf}:preflight",
                        "--sota", "Repo Authority:https://example.com/auth",
                        "--token", str(token))
            assert p.returncode == 0, p.stderr
            payload = json.loads(p.stdout)
            assert payload["record"]["authority"] is not None
            assert not token.exists()

            exec_token = _make_token(tmp_path / "cli-exec-token.json", mission, op, entries)
            p = run_cli("--phase", "EXECUTING",
                        "--evidence", f"{evidence}:cli-ev",
                        "--evidence", f"{pf}:preflight",
                        "--token", str(exec_token))
            assert p.returncode == 0, p.stderr
            assert json.loads(p.stdout)["ok"] is True
            p = run_cli("--phase", "VERIFIED",
                        "--verification", f"{verify_art}:cli-verify")
            assert p.returncode == 0, p.stderr
            assert json.loads(p.stdout)["ok"] is True

            # --verify happy + tampered
            p = run_cli("--verify")
            assert p.returncode == 0
            assert json.loads(p.stdout)["ok"] is True
            lines = journal.read_text(encoding="utf-8").splitlines()
            rec = json.loads(lines[1]); rec["actor"] = "evil"
            lines[1] = json.dumps(rec)
            journal.write_text("\n".join(lines) + "\n", encoding="utf-8")
            p = run_cli("--verify")
            assert p.returncode == 1
            assert json.loads(p.stdout)["ok"] is False

        capsys.readouterr()  # absorb nothing: subprocess stdout is captured internally


def test_cli_rejects_malformed_garbled_input(monkeypatch):
    import tempfile
    from tests.conftest import _REAL_POPEN
    from unittest.mock import patch

    with tempfile.TemporaryDirectory() as d:
        tmp_path = Path(d)
        journal = tmp_path / "g" / "gate" / "journal.jsonl"
        monkeypatch.setenv("RESEARCH_GATE_JOURNAL", str(journal))
        script = Path(rg.__file__)
        env = {**os.environ, "RESEARCH_GATE_JOURNAL": str(journal)}
        with patch("subprocess.Popen", new=_REAL_POPEN):
            import subprocess

            # unknown phase -> exit 1, JSON stdout
            p = subprocess.run(
                [sys.executable, str(script), "--mission", "mx", "--op", "ox",
                 "--phase", "BOGUS"],
                capture_output=True, text=True, env=env, timeout=60, cwd=str(tmp_path))
            assert p.returncode == 1
            payload = json.loads(p.stdout)
            assert payload["ok"] is False
            assert "phase" in payload["error"]

            # missing journal for --verify -> exit 1, no crash
            p = subprocess.run(
                [sys.executable, str(script), "--mission", "mx", "--verify"],
                capture_output=True, text=True, env=env, timeout=60, cwd=str(tmp_path))
            assert p.returncode == 1
            payload = json.loads(p.stdout)
            assert payload["ok"] is False
            assert "does not exist" in payload["errors"][0]

            # garbage journal content -> verify fails cleanly
            journal.parent.mkdir(parents=True, exist_ok=True)
            journal.write_text("{not json\n", encoding="utf-8")
            p = subprocess.run(
                [sys.executable, str(script), "--mission", "mx", "--verify"],
                capture_output=True, text=True, env=env, timeout=60, cwd=str(tmp_path))
            assert p.returncode == 1
            payload = json.loads(p.stdout)
            assert payload["ok"] is False


# --------------------------------------------------------------------------
# RT round 10: KEYED chain + token — forge/mint/replay refusals
# --------------------------------------------------------------------------


def test_forge_mint_without_key_refused(tmp_path, monkeypatch):
    """An agent with file-write cannot mint a passing token without the key:
    mint refuses, and a hand-written unsigned token fails validation."""
    journal = tmp_path / "j.jsonl"
    monkeypatch.setenv("RESEARCH_GATE_JOURNAL", str(journal))
    mission, op = "mkey1", "opkey1"
    evidence = _evidence_file(tmp_path)
    entries = _build_to_reconciled(tmp_path, journal, mission, op, monkeypatch,
                                   [evidence])

    rg._set_gate_key(None)
    try:
        with pytest.raises(ValueError, match="SWARM_GATE_KEY"):
            rg.mint_token(mission, op, op, rg.evidence_hash(entries),
                          _future_expires(), nonce="n1")
        # hand-minted unsigned token (self-computable fields only) is refused
        forged = {
            "v": 1, "mission": mission, "operation_id": op, "scope": op,
            "evidence_hash": rg.evidence_hash(entries),
            "expires_utc": _future_expires(), "nonce": "attacker-nonce",
        }
        token = tmp_path / "forged-token.json"
        token.write_text(json.dumps(forged), encoding="utf-8")
        ok, payload = rg.transition(
            mission, op, "AUTHORIZED",
            evidence_paths=_evidence_args(tmp_path, evidence),
            sota_refs=[("T", "https://example.com")],
            token_path=str(token))
        assert ok is False
        assert "SWARM_GATE_KEY" in payload["error"]
        assert token.exists()  # nothing consumed on refusal
    finally:
        rg._set_gate_key(GATE_KEY)


def test_copied_token_replay_refused_by_nonce_registry(tmp_path, monkeypatch):
    """A COPIED one-shot token (same nonce) cannot replay: the nonce is
    recorded in the keyed chain at first consumption and the second use — even
    with the copy still on disk — is refused."""
    journal = tmp_path / "j.jsonl"
    monkeypatch.setenv("RESEARCH_GATE_JOURNAL", str(journal))
    mission, op = "mkey2", "opkey2"
    evidence = _evidence_file(tmp_path, "e.txt", content="v1")
    entries = _build_to_reconciled(tmp_path, journal, mission, op, monkeypatch,
                                   [evidence])

    token = _make_token(tmp_path / "token.json", mission, op, entries)
    # attacker copies the token BEFORE the first use
    copy = tmp_path / "token-copy.json"
    copy.write_text(token.read_text(encoding="utf-8"), encoding="utf-8")

    ok, rec = rg.transition(mission, op, "AUTHORIZED",
                            evidence_paths=_evidence_args(tmp_path, evidence),
                            sota_refs=[("T", "https://example.com")],
                            token_path=str(token))
    assert ok, rec
    assert not token.exists()  # original consumed (file deleted)
    assert copy.exists()  # but the copy survives
    assert rec["authority"]["token_nonce"]

    # EXECUTING with the surviving COPY (same nonce) -> refused by the
    # persistent one-shot registry, not by file absence.
    ok, payload = rg.transition(mission, op, "EXECUTING",
                                evidence_paths=_evidence_args(tmp_path, evidence),
                                token_path=str(copy))
    assert ok is False
    assert "nonce" in payload["error"] and "replay" in payload["error"], payload
    assert copy.exists()  # refused BEFORE consumption


def test_re_derived_journal_without_key_fails_verify_chain(tmp_path, monkeypatch):
    """:func:`verify_chain` is keyed: a journal re-derived by recomputing plain
    SHA-256 hashes (an agent with file-write) must FAIL to verify."""
    journal = tmp_path / "j.jsonl"
    monkeypatch.setenv("RESEARCH_GATE_JOURNAL", str(journal))
    mission, op = "mkey3", "opkey3"
    evidence = _evidence_file(tmp_path)
    _build_to_reconciled(tmp_path, journal, mission, op, monkeypatch, [evidence])
    ok, errors = rg.verify_chain(journal)
    assert ok, errors

    # attacker re-derives: recompute every record_hash with PLAIN sha256 and
    # splice the prev chain
    import hashlib

    records = rg._read_records(journal)
    prev = ""
    for i, rec in enumerate(records):
        rec["prev"] = prev
        body = {k: v for k, v in rec.items() if k != "record_hash"}
        rec["record_hash"] = hashlib.sha256(
            rg._canon(body).encode("utf-8")).hexdigest()
        prev = rec["record_hash"]
    journal.write_text("\n".join(json.dumps(r) for r in records) + "\n",
                       encoding="utf-8")

    ok, errors = rg.verify_chain(journal)
    assert ok is False
    assert any("record_hash" in e for e in errors)


def test_verify_chain_refuses_without_key(tmp_path, monkeypatch):
    """Fail-closed: with the key unset, chain verification of a non-empty
    journal REFUSES (never unauthenticated acceptance)."""
    journal = tmp_path / "j.jsonl"
    monkeypatch.setenv("RESEARCH_GATE_JOURNAL", str(journal))
    mission, op = "mkey4", "opkey4"
    evidence = _evidence_file(tmp_path)
    _build_to_reconciled(tmp_path, journal, mission, op, monkeypatch, [evidence])

    rg._set_gate_key(None)
    try:
        ok, errors = rg.verify_chain(journal)
        assert ok is False
        assert any("SWARM_GATE_KEY" in e for e in errors)
    finally:
        rg._set_gate_key(GATE_KEY)


# --------------------------------------------------------------------------
# RT round 10c: terminal truncation anchor — journal truncation is LOUD
# --------------------------------------------------------------------------
def test_10c_truncated_journal_fails_only_on_anchor(tmp_path, monkeypatch):
    """A same-user file-writer truncating the journal to N-1 records leaves an
    internally-valid keyed chain (the hash chain carries no length anchor), so
    the failure must come EXCLUSIVELY from the count anchor: verify_chain
    fails with the truncation message and no other error, and the NEXT
    transition refuses before appending."""
    journal = tmp_path / "j.jsonl"
    monkeypatch.setenv("RESEARCH_GATE_JOURNAL", str(journal))
    mission, op = "m10c1", "op10c1"
    evidence = _evidence_file(tmp_path)
    _build_to_reconciled(tmp_path, journal, mission, op, monkeypatch, [evidence])
    ok, errors = rg.verify_chain(journal)
    assert ok, errors

    lines = journal.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 5  # CREATED, PREFLIGHTED, PLAN, RESEARCH, RECONCILED
    # truncate to N-1: every remaining record still chains (valid prefix)
    journal.write_text("\n".join(lines[:-1]) + "\n", encoding="utf-8")

    # (b) verify_chain fails ONLY because of the anchor
    ok, errors = rg.verify_chain(journal)
    assert ok is False
    assert errors == [
        "journal truncated/rewritten (anchor mismatch) — possible token replay"
    ], errors

    # the next transition must refuse too (nothing appended to a truncated
    # journal that verifies as a prefix — the anchor is checked pre-append)
    ok, payload = rg.transition(
        mission, op, "RECONCILED",
        evidence_paths=_evidence_args(tmp_path, evidence),
        sota_refs=[("T", "https://example.com")])
    assert ok is False
    assert "prior journal invalid" in payload["error"]
    assert "anchor mismatch" in payload["error"], payload

    # (c) key absent: the anchor check fails closed like the rest
    rg._set_gate_key(None)
    try:
        ok, errors = rg.verify_chain(journal)
        assert ok is False
        assert any("SWARM_GATE_KEY" in e for e in errors)
    finally:
        rg._set_gate_key(GATE_KEY)


def test_10c_tampered_anchor_fails(tmp_path, monkeypatch):
    """The anchor is keyed: a count tamper and a MAC tamper both refuse."""
    journal = tmp_path / "j.jsonl"
    monkeypatch.setenv("RESEARCH_GATE_JOURNAL", str(journal))
    mission, op = "m10c2", "op10c2"
    evidence = _evidence_file(tmp_path)
    _build_to_reconciled(tmp_path, journal, mission, op, monkeypatch, [evidence])
    ok, errors = rg.verify_chain(journal)
    assert ok, errors

    anchor = rg._chainlen_path(journal)
    lines = anchor.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2 and lines[0] == "5"
    # (a) count tampered (claims one more record than the journal has)
    anchor.write_text(f"{int(lines[0]) + 1}\n{lines[1]}\n", encoding="utf-8")
    ok, errors = rg.verify_chain(journal)
    assert ok is False
    assert "anchor mismatch" in errors[0]
    # (b) MAC tampered (count stays honest; the keyed MAC must still refuse)
    anchor.write_text(f"{lines[0]}\ntampered-mac\n", encoding="utf-8")
    ok, errors = rg.verify_chain(journal)
    assert ok is False
    assert "anchor mismatch" in errors[0]
    # honest chain -> ok (restored anchor verifies again)
    rg._write_anchor(journal, 5)
    ok, errors = rg.verify_chain(journal)
    assert ok, errors