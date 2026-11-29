"""Persistence test — the research gate survives a GENUINE process restart.

Simulates a real restart: the journal is built (PLAN..AUTHORIZED), then the
transition code path is left entirely (fresh interpreter via subprocess), and
EXECUTING/VERIFIED resume from the persisted journal on disk. Proves:

* a restart cannot EXECUTING without a fresh, valid operator token — replays of
  the already-consumed token refuse;
* a fresh token created AFTER the restart authorizes EXECUTING in the new
  process; VERIFIED then completes;
* verify_chain reloads the whole chain correctly after the restart;
* a NEW mission cannot reuse the old mission's token (cross-mission refusal),
  even across processes.

Scope honesty: the token file is a stand-in written by the test in the role of
the operator (who invents one-shot tokens out-of-band). The module never sees
the token content, only its canonical hash.
"""
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import pytest

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "tools" / "opencode-maint")
)
from research_gate.research_gate import (  # noqa: E402
    _evidence_entries,
    evidence_hash,
    mint_token,
    transition,
    verify_chain,
)

from tests.conftest import _REAL_POPEN  # noqa: E402

RESEARCH_GATE_PY = (
    Path(__file__).resolve().parents[1]
    / "tools" / "opencode-maint" / "research_gate" / "research_gate.py"
)

GATE_KEY = "research-gate-persistence-key"


@pytest.fixture(autouse=True)
def _gate_key_fixture(monkeypatch):
    """The gate is KEYED: pin the key in-process and in child environments."""
    from research_gate import research_gate as rg

    monkeypatch.setenv(rg._GATE_KEY_ENV, GATE_KEY)
    rg._set_gate_key(GATE_KEY)
    yield
    rg._set_gate_key(None)


def _future_expires(days: int = 2) -> str:
    return (datetime.now(timezone.utc) + timedelta(days=days)).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )


def _operator_token(path: Path, mission: str, op: str, entries: list[dict]) -> Path:
    path.write_text(json.dumps(mint_token(
        mission=mission,
        op=op,
        scope=op,
        evidence_hash=evidence_hash(entries),
        expires_utc=_future_expires(),
    )), encoding="utf-8")
    return path


def _cli(tmp_path: Path, journal: Path, mission: str, op: str, *args):
    """Run the module's main() CLI in a FRESH interpreter (real restart).

    ``args`` is a flat list; ``--evidence`` tokens must each follow their own
    ``--evidence`` flag, so callers pass flags expanded per artifact.
    """
    env = dict(os.environ)
    env["RESEARCH_GATE_JOURNAL"] = str(journal)
    env["SWARM_GATE_KEY"] = GATE_KEY  # children re-load the key from the env
    return subprocess.run(
        [sys.executable, str(RESEARCH_GATE_PY),
         "--mission", mission, "--op", op, *args],
        capture_output=True, text=True, timeout=60, cwd=str(tmp_path), env=env,
    )


def _ev_cli_args(mission_env) -> list[str]:
    """Repeatable CLI flags for the evidence set (artifact + preflight)."""
    return ["--evidence", f"{mission_env['evidence']}:primary",
            "--evidence", f"{mission_env['preflight']}:preflight"]


@pytest.fixture()
def mission_env(tmp_path, monkeypatch):
    journal = tmp_path / "mission" / "gate" / "journal.jsonl"
    monkeypatch.setenv("RESEARCH_GATE_JOURNAL", str(journal))
    evidence = tmp_path / "evidence.md"
    evidence.write_text("evidence-body-v1", encoding="utf-8")
    verify = tmp_path / "verify.md"
    verify.write_text("verify-body", encoding="utf-8")
    preflight = tmp_path / "preflight.json"
    preflight.write_text(json.dumps({
        "ready": True,
        "probes": [{"name": "workspace_rw", "required": True,
                    "result": "PASS", "evidence": "probe"}],
        "ran_at": "2026-11-29T00:00:00Z",
    }), encoding="utf-8")
    return {
        "journal": journal, "evidence": evidence, "verify": verify,
        "preflight": preflight,
        "mission": "persist-mission", "op": "persist-op",
    }


def _build_through_authorized_in_process(mission_env):
    ok, rec = transition(mission_env["mission"], mission_env["op"], "MISSION_CREATED")
    assert ok, rec
    ok, rec = transition(mission_env["mission"], mission_env["op"], "PREFLIGHTED",
                         evidence_paths=[f"{mission_env['preflight']}:preflight"])
    assert ok, rec
    ok, rec = transition(mission_env["mission"], mission_env["op"], "PLAN")
    assert ok, rec
    ok, rec = transition(mission_env["mission"], mission_env["op"], "RESEARCH")
    assert ok, rec
    ok, rec = transition(
        mission_env["mission"], mission_env["op"], "RECONCILED",
        evidence_paths=[f"{mission_env['evidence']}:primary",
                        f"{mission_env['preflight']}:preflight"],
        sota_refs=[("AGENTS.md 3.7.4-3.7.6", "https://example.com/authority")],
    )
    assert ok, rec
    entries = _ev_entries(mission_env)
    token = mission_env["journal"].parent / "token.json"
    _operator_token(token, mission_env["mission"], mission_env["op"], entries)
    ok, rec = transition(
        mission_env["mission"], mission_env["op"], "AUTHORIZED",
        evidence_paths=[f"{mission_env['evidence']}:primary",
                        f"{mission_env['preflight']}:preflight"],
        sota_refs=[("AGENTS.md 3.7.4-3.7.6", "https://example.com/authority")],
        token_path=str(token),
    )
    assert ok, rec
    assert not token.exists()  # consumed at authorization time
    # the token was deleted during the FIRST process lifetime: any replay in a
    # later process has no file to present
    return entries


def _ev_entries(mission_env) -> list[dict]:
    return _evidence_entries(
        [str(mission_env["evidence"]), str(mission_env["preflight"])]
    )


def _ev_args(mission_env) -> list[str]:
    return [f"{mission_env['evidence']}:primary",
            f"{mission_env['preflight']}:preflight"]


def test_restart_resumes_from_disk(mission_env, tmp_path):
    """EXECUTING after a genuine process restart refuses without a fresh token,
    succeeds with one, then VERIFIED — and verify_chain reloads the chain."""
    journal = mission_env["journal"]
    _build_through_authorized_in_process(mission_env)

    # state recovery: the chain is reloadable from the file we wrote
    ok, errors = verify_chain(journal)
    assert ok, errors
    lines = journal.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 6  # CREATED, PREFLIGHTED, PLAN, RESEARCH, RECONCILED, AUTHORIZED

    with patch("subprocess.Popen", new=_REAL_POPEN):
        # RESTART #1: fresh interpreter, resume with EXECUTING and NO token.
        # The stale token file was deleted by the AUTHORIZED transition in the
        # previous process; a replay/absent-token attempt must refuse.
        p = _cli(tmp_path, journal, mission_env["mission"], mission_env["op"],
                 "--phase", "EXECUTING", *_ev_cli_args(mission_env))
        assert p.returncode == 1, p.stdout
        payload = json.loads(p.stdout)
        assert payload["ok"] is False
        assert any(
            needle in payload["error"]
            for needle in ("token", "AUTHORIZED")
        ), payload
        # the journal did not grow on a refusal
        assert len(journal.read_text(encoding="utf-8").splitlines()) == 6

        # RESTART #2: a FRESH token created after the restart authorizes EXECUTING
        entries = _ev_entries(mission_env)
        fresh_token = tmp_path / "fresh-token.json"
        _operator_token(fresh_token, mission_env["mission"],
                        mission_env["op"], entries)
        p = _cli(tmp_path, journal, mission_env["mission"], mission_env["op"],
                 "--phase", "EXECUTING", *_ev_cli_args(mission_env),
                 "--token", str(fresh_token))
        assert p.returncode == 0, p.stdout
        payload = json.loads(p.stdout)
        assert payload["ok"] is True
        assert payload["record"]["phase"] == "EXECUTING"
        assert not fresh_token.exists()  # one-shot: consumed at EXECUTING too

        # RESTART #3: VERIFIED in another fresh interpreter
        p = _cli(tmp_path, journal, mission_env["mission"], mission_env["op"],
                 "--phase", "VERIFIED",
                 "--verification", f"{mission_env['verify']}:final")
        assert p.returncode == 0, p.stdout
        payload = json.loads(p.stdout)
        assert payload["ok"] is True
        assert payload["record"]["phase"] == "VERIFIED"

        # full chain reload after all restarts
        p = _cli(tmp_path, journal, mission_env["mission"], mission_env["op"],
                 "--verify")
        assert p.returncode == 0, p.stdout
        payload = json.loads(p.stdout)
        assert payload["ok"] is True


def test_new_mission_cannot_reuse_old_token_across_processes(mission_env, tmp_path):
    """A NEW mission's EXECUTING refuses the old mission's token even when the
    old token file still exists on disk and the call crosses processes."""
    _build_through_authorized_in_process(mission_env)

    other_journal = tmp_path / "other-mission" / "gate" / "journal.jsonl"
    other_evidence = tmp_path / "other-evidence.md"
    other_evidence.write_text("other-evidence", encoding="utf-8")
    other_preflight = tmp_path / "other-preflight.json"
    other_preflight.write_text(json.dumps({
        "ready": True,
        "probes": [{"name": "shell_exec", "required": True,
                    "result": "PASS", "evidence": "probe"}],
        "ran_at": "2026-11-29T00:00:00Z",
    }), encoding="utf-8")
    other_ev_args = [f"{other_evidence}:ev", f"{other_preflight}:preflight"]

    # build the OTHER mission up through AUTHORIZED (in-process)
    with patch.dict(os.environ, {"RESEARCH_GATE_JOURNAL": str(other_journal)}):
        ok, _ = transition("other-mission", "other-op", "MISSION_CREATED")
        assert ok
        ok, _ = transition("other-mission", "other-op", "PREFLIGHTED",
                           evidence_paths=[f"{other_preflight}:preflight"])
        assert ok
        ok, _ = transition("other-mission", "other-op", "PLAN")
        assert ok
        ok, _ = transition("other-mission", "other-op", "RESEARCH")
        assert ok
        ok, _ = transition(
            "other-mission", "other-op", "RECONCILED",
            evidence_paths=other_ev_args,
            sota_refs=[("T", "https://example.com")],
        )
        assert ok
        other_entries = _evidence_entries(
            [str(other_evidence), str(other_preflight)])
        other_auth_token = other_journal.parent / "other-auth-token.json"
        _operator_token(other_auth_token, "other-mission", "other-op", other_entries)
        ok, _ = transition(
            "other-mission", "other-op", "AUTHORIZED",
            evidence_paths=other_ev_args,
            sota_refs=[("T", "https://example.com")],
            token_path=str(other_auth_token),
        )
        assert ok
        assert not other_auth_token.exists()

    with patch("subprocess.Popen", new=_REAL_POPEN):
        # EXECUTING the OTHER mission while presenting the OLD mission's token
        # (left on disk, un-consumed): cross-mission binding -> refuse
        old_entries = _ev_entries(mission_env)
        old_token = tmp_path / "old-mission-token.json"
        _operator_token(old_token, mission_env["mission"],
                        mission_env["op"], old_entries)
        p = _cli(tmp_path, other_journal, "other-mission", "other-op",
                 "--phase", "EXECUTING",
                 "--evidence", f"{other_evidence}:ev",
                 "--evidence", f"{other_preflight}:preflight",
                 "--token", str(old_token))
        assert p.returncode == 1, p.stdout
        payload = json.loads(p.stdout)
        assert payload["ok"] is False
        assert "token bound to mission" in payload["error"]
        assert len(other_journal.read_text(encoding="utf-8").splitlines()) == 6
        assert old_token.exists()  # rejected before consumption

        # a correctly-bound fresh token for the OTHER mission authorizes it
        other_entries = _evidence_entries(
            [str(other_evidence), str(other_preflight)])
        other_exec_token = tmp_path / "other-exec-token.json"
        _operator_token(other_exec_token, "other-mission", "other-op", other_entries)
        p = _cli(tmp_path, other_journal, "other-mission", "other-op",
                 "--phase", "EXECUTING",
                 "--evidence", f"{other_evidence}:ev",
                 "--evidence", f"{other_preflight}:preflight",
                 "--token", str(other_exec_token))
        assert p.returncode == 0, p.stdout
        assert json.loads(p.stdout)["ok"] is True
        assert not other_exec_token.exists()