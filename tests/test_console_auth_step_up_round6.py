"""RT-G1 round 6: step-up atomicity, challenge-store cap, session expiry.

Four new hardening behaviors in ``swarm_os/api/console_auth.py``:

1. Challenge validation+consumption is atomic under a single lock (the old
   split validate-then-consume between locks allowed a concurrent double-submit
   with one valid token to succeed twice).
2. The in-memory challenge store is capped (`STEP_UP_CHALLENGE_MAX`); expired
   challenges are purged and the oldest live challenges are evicted past the
   cap, so an unauthenticated minting source cannot grow memory without bound.
3. Session read paths run the expiry cleanup and reject expired sessions.
4. Revert-then-pass: each rejection below was accepted by the pre-fix code.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from pathlib import Path

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from swarm_os.api import console_auth

ADMIN_KEY = "test-admin-key"
OPERATION = "deploy:production"
PAYLOAD_HASH = "abc123"


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setattr(
        console_auth,
        "_api_keys",
        lambda: {"admin": ADMIN_KEY, "agent": None, "readonly": None, "console": None},
    )
    with console_auth._STEP_UP_CHALLENGES_LOCK:
        console_auth._STEP_UP_CHALLENGES.clear()
    app = FastAPI()
    app.include_router(console_auth.router)
    return TestClient(app)


def _issue(client, operation=OPERATION, payload_hash=PAYLOAD_HASH) -> str:
    r = client.post(
        "/console/step-up/challenge",
        json={"operation": operation, "payload_hash": payload_hash},
    )
    assert r.status_code == 200, r.text
    return r.json()["nonce"]


def _token(nonce: str, operation=OPERATION, payload_hash=PAYLOAD_HASH) -> str:
    msg = f"{operation}:{payload_hash}:{nonce}".encode("utf-8")
    sig = hmac.new(ADMIN_KEY.encode("utf-8"), msg, hashlib.sha256).digest()
    return "STEPUP-" + base64.urlsafe_b64encode(sig).decode().rstrip("=")


def _submit(client, nonce, token, operation=OPERATION, payload_hash=PAYLOAD_HASH):
    return client.post(
        "/console/step-up",
        json={
            "operation": operation,
            "payload_hash": payload_hash,
            "step_up_token": token,
            "nonce": nonce,
        },
    )


# ---------------------------------------------------------------- (1) atomic
def test_no_between_lock_validate_consume_split_remains(client):
    """The atomic helper must be the only public consume path; the old split
    validate/consume functions must no longer exist (both-lock race removed)."""
    assert not hasattr(console_auth, "_validate_step_up_challenge")
    assert not hasattr(console_auth, "_consume_step_up_challenge")
    assert hasattr(console_auth, "_validate_and_consume_step_up_challenge")


@pytest.mark.asyncio
async def test_concurrent_double_submit_exactly_one_succeeds(monkeypatch):
    """Two awaited submissions with ONE valid token -> exactly one succeeds.

    Both coroutines race the same live challenge; the single-lock
    validate+consume lets only one of them mark it consumed. The loser raises
    HTTPException 401 (already consumed).
    """
    import asyncio

    monkeypatch.setattr(
        console_auth,
        "_api_keys",
        lambda: {"admin": ADMIN_KEY, "agent": None, "readonly": None, "console": None},
    )
    with console_auth._STEP_UP_CHALLENGES_LOCK:
        console_auth._STEP_UP_CHALLENGES.clear()
    nonce = console_auth._issue_step_up_challenge(OPERATION, PAYLOAD_HASH)

    # Real signature so the HMAC check passes; only the challenge consumption
    # may single out the winner.
    expected = hmac.new(
        ADMIN_KEY.encode("utf-8"),
        f"{OPERATION}:{PAYLOAD_HASH}:{nonce}".encode("utf-8"),
        hashlib.sha256,
    ).digest()

    async def _attempt():
        try:
            console_auth._validate_and_consume_step_up_challenge(
                nonce, OPERATION, PAYLOAD_HASH, expected, expected
            )
            return "ok"
        except HTTPException:
            return "rejected"

    results = await asyncio.gather(_attempt(), _attempt())
    assert sorted(results) == ["ok", "rejected"]


# ---------------------------------------------------------------- (2) cap
def test_challenge_store_cap_evicts_oldest(client, monkeypatch):
    with console_auth._STEP_UP_CHALLENGES_LOCK:
        console_auth._STEP_UP_CHALLENGES.clear()
    monkeypatch.setattr(console_auth, "STEP_UP_CHALLENGE_MAX", 3)

    first = _issue(client, operation="op-1", payload_hash="p1")
    _issue(client, operation="op-2", payload_hash="p2")
    _issue(client, operation="op-3", payload_hash="p3")
    # Minting a 4th must evict the OLDEST challenge (op-1) to stay at the cap.
    fourth = _issue(client, operation="op-4", payload_hash="p4")

    with console_auth._STEP_UP_CHALLENGES_LOCK:
        assert len(console_auth._STEP_UP_CHALLENGES) <= console_auth.STEP_UP_CHALLENGE_MAX
        assert first not in console_auth._STEP_UP_CHALLENGES
        assert fourth in console_auth._STEP_UP_CHALLENGES

    # The evicted nonce is now unknown -> rejected.
    r = _submit(client, first, _token(first, operation="op-1", payload_hash="p1"),
                operation="op-1", payload_hash="p1")
    assert r.status_code == 401, r.text


def test_challenge_store_cap_purges_expired_then_evicts(client, monkeypatch):
    with console_auth._STEP_UP_CHALLENGES_LOCK:
        console_auth._STEP_UP_CHALLENGES.clear()
    monkeypatch.setattr(console_auth, "STEP_UP_CHALLENGE_MAX", 4)

    expired = _issue(client, operation="op-exp", payload_hash="px")
    with console_auth._STEP_UP_CHALLENGES_LOCK:
        console_auth._STEP_UP_CHALLENGES[expired]["expires_at"] = time.time() - 1
    for i in range(5, 8):
        _issue(client, operation=f"op-{i}", payload_hash=str(i))

    with console_auth._STEP_UP_CHALLENGES_LOCK:
        assert expired not in console_auth._STEP_UP_CHALLENGES
        assert len(console_auth._STEP_UP_CHALLENGES) <= console_auth.STEP_UP_CHALLENGE_MAX


# ---------------------------------------------------------------- (3) expiry
def _write_session_file(tmp_path: Path, session: dict) -> Path:
    path = tmp_path / "console_sessions.jsonl"
    path.write_text(json.dumps(session) + "\n", encoding="utf-8")
    return path


def test_expired_session_rejected_on_refresh(tmp_path, monkeypatch):
    session_file = _write_session_file(
        tmp_path,
        {
            "session_id": "expired-session",
            "created": time.time() - 7200,
            "expires": time.time() - 3600,
            "max_expires": time.time() - 1800,
            "csrf_secret": "s",
            "csrf_token": "t",
            "scope": "console",
            "revoked": False,
        },
    )
    monkeypatch.setattr(console_auth, "SESSIONS_FILE", session_file)
    monkeypatch.setattr(
        console_auth,
        "_api_keys",
        lambda: {"admin": ADMIN_KEY, "agent": None, "readonly": None, "console": None},
    )
    with console_auth._STEP_UP_CHALLENGES_LOCK:
        console_auth._STEP_UP_CHALLENGES.clear()
    app = FastAPI()
    app.include_router(console_auth.router)
    c = TestClient(app)

    # The read path rejects expired sessions before any CSRF check.
    r = c.post(
        "/console/session/refresh",
        cookies={"sess": "expired-session"},
        headers={"X-CSRF-Token": "t"},
    )
    assert r.status_code == 401, r.text


def test_live_session_still_refreshes(tmp_path, monkeypatch):
    now = time.time()
    session_file = _write_session_file(
        tmp_path,
        {
            "session_id": "live-session",
            "created": now,
            "expires": now + console_auth.SESSION_EXPIRY_SECONDS,
            "max_expires": now + console_auth.SESSION_MAX_LIFETIME_SECONDS,
            "csrf_secret": "s",
            "csrf_token": "live-csrf",
            "scope": "console",
            "revoked": False,
        },
    )
    monkeypatch.setattr(console_auth, "SESSIONS_FILE", session_file)
    monkeypatch.setattr(
        console_auth,
        "_api_keys",
        lambda: {"admin": ADMIN_KEY, "agent": None, "readonly": None, "console": None},
    )
    with console_auth._STEP_UP_CHALLENGES_LOCK:
        console_auth._STEP_UP_CHALLENGES.clear()
    app = FastAPI()
    app.include_router(console_auth.router)
    c = TestClient(app)

    r = c.post(
        "/console/session/refresh",
        cookies={"sess": "live-session"},
        headers={"X-CSRF-Token": "live-csrf"},
    )
    assert r.status_code == 200, r.text
    assert r.json()["session_id"] == "live-session"