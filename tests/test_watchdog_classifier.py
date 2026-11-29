"""Watchdog classifier tests — the three states the owner required, plus guardrails.

Pure-logic tests: no live session, no network, no `opencode` call.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
WD = REPO / "tools" / "opencode-maint" / "watchdog.py"


def _load():
    spec = importlib.util.spec_from_file_location("wd", WD)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def _session(*, status=None, outcome=None, updated=1000, inp=10, out=2, reason=0):
    return {
        "status": status,
        "outcome": outcome,
        "time": {"updated": updated, "busy": 900},
        "tokens": {"input": inp, "output": out, "reasoning": reason},
    }


MIN = 60_000


# ---- 1. genuinely progressing long-running agent -------------------------
def test_progressing_agent_is_working_and_never_stalled():
    wd = _load()
    prev = wd.fingerprint(_session(updated=1000, out=2))
    cur = _session(updated=2000, out=9)  # counters advanced
    # even after a long wall time, advancement wins
    assert wd.classify(cur=cur, prev_fp=prev, unchanged_ms=90 * MIN, threshold_ms=25 * MIN) == "WORKING"


# ---- 2. tool-waiting agent ----------------------------------------------
def test_named_waiting_is_waiting_not_stalled():
    wd = _load()
    cur = _session(status=None, updated=1000, out=2)
    prev = wd.fingerprint(cur)
    # frozen fingerprint, way past threshold, but a named condition exists
    assert wd.classify(cur=cur, prev_fp=prev, unchanged_ms=90 * MIN,
                       threshold_ms=25 * MIN, waiting=True) == "WAITING"


def test_retry_status_is_waiting_not_stalled():
    wd = _load()
    cur = _session(status="retry", updated=1000, out=2)
    prev = wd.fingerprint(cur)
    assert wd.classify(cur=cur, prev_fp=prev, unchanged_ms=90 * MIN,
                       threshold_ms=25 * MIN) == "WAITING"


# ---- 3. genuinely stalled agent -----------------------------------------
def test_frozen_fingerprint_past_threshold_is_stalled():
    wd = _load()
    cur = _session(updated=1000, out=2, reason=5)
    prev = wd.fingerprint(cur)
    assert wd.classify(cur=cur, prev_fp=prev, unchanged_ms=26 * MIN,
                       threshold_ms=25 * MIN) == "STALLED"


def test_frozen_but_within_threshold_is_not_yet_stalled():
    wd = _load()
    cur = _session(updated=1000, out=2)
    prev = wd.fingerprint(cur)
    assert wd.classify(cur=cur, prev_fp=prev, unchanged_ms=10 * MIN,
                       threshold_ms=25 * MIN) == "WORKING"


# ---- terminal settlement -------------------------------------------------
@pytest.mark.parametrize("outcome", ["succeeded", "failed", "interrupted"])
def test_terminal_outcome_is_complete(outcome):
    wd = _load()
    cur = _session(outcome=outcome)
    assert wd.classify(cur=cur, prev_fp=None, unchanged_ms=0, threshold_ms=25 * MIN) == "COMPLETE"


# ---- guardrails ----------------------------------------------------------
def test_fingerprint_changes_when_any_counter_or_timestamp_changes():
    wd = _load()
    base = wd.fingerprint(_session())
    assert base != wd.fingerprint(_session(updated=1001))
    assert base != wd.fingerprint(_session(out=3))
    assert base != wd.fingerprint(_session(reason=1))
    assert base != wd.fingerprint(_session(inp=11))


def test_watchdog_never_targets_parent_or_self(tmp_path):
    """tick() must skip the parent and OPENCODE_SESSION_ID; verified via children_of stub."""
    wd = _load()
    wd.STATE = tmp_path / "state.json"
    seen = []

    def fake_children(parent):
        return [
            {"id": parent, "agent": "parent"},
            {"id": "ses_self", "agent": "self"},
            {"id": "ses_child", "agent": "researcher",
             "status": None, "outcome": None,
             "time": {"updated": 1}, "tokens": {"input": 1, "output": 1, "reasoning": 0}},
        ]

    wd.children_of = fake_children
    wd.named_waiting = lambda sid: False
    import os
    os.environ["OPENCODE_SESSION_ID"] = "ses_self"
    try:
        rep = wd.tick("ses_parent", 25 * MIN, apply_interrupt=False, confirm_s=0)
    finally:
        os.environ.pop("OPENCODE_SESSION_ID", None)
    ids = [r["session"] for r in rep]
    assert "ses_parent" not in ids
    assert "ses_self" not in ids
    assert ids == ["ses_child"]
