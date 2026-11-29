"""RT-G1(real): step-up replay protection.

The pre-fix /step-up accepted any valid HMAC(admin_key, "op:payload_hash") with no
nonce and no consumption, so a captured token could be replayed indefinitely. The
fix binds each token to a single-use, expiring, operation-bound challenge nonce.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import time

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from swarm_os.api import console_auth

ADMIN_KEY = "test-admin-key"
OPERATION = "deploy:production"
PAYLOAD_HASH = "abc123"


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setattr(
        console_auth, "_api_keys", lambda: {"admin": ADMIN_KEY, "agent": None,
                                            "readonly": None, "console": None}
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
    """STEPUP-<base64url(hmac_sha256(admin_key, "op:payload_hash:nonce"))>."""
    msg = f"{operation}:{payload_hash}:{nonce}".encode("utf-8")
    sig = hmac.new(ADMIN_KEY.encode("utf-8"), msg, hashlib.sha256).digest()
    return "STEPUP-" + base64.urlsafe_b64encode(sig).decode().rstrip("=")


def _old_scheme_token(operation=OPERATION, payload_hash=PAYLOAD_HASH) -> str:
    """The pre-fix token: HMAC over operation:payload_hash only (no nonce)."""
    msg = f"{operation}:{payload_hash}".encode("utf-8")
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


def test_valid_challenge_token_is_authorized(client):
    """(1) Valid challenge + token -> 200 authorized."""
    nonce = _issue(client)
    r = _submit(client, nonce, _token(nonce))
    assert r.status_code == 200, r.text
    assert r.json() == {"authorized": True, "operation": OPERATION}


def test_same_token_replayed_is_rejected(client):
    """(2) Same token replay -> rejected (consumed single-use nonce)."""
    nonce = _issue(client)
    token = _token(nonce)
    first = _submit(client, nonce, token)
    assert first.status_code == 200, first.text
    replay = _submit(client, nonce, token)
    assert replay.status_code in (401, 403), replay.text


def test_expired_nonce_is_rejected(client):
    """(3) Expired nonce -> rejected."""
    nonce = _issue(client)
    with console_auth._STEP_UP_CHALLENGES_LOCK:
        console_auth._STEP_UP_CHALLENGES[nonce]["expires_at"] = time.time() - 1
    r = _submit(client, nonce, _token(nonce))
    assert r.status_code in (401, 403), r.text


def test_wrong_nonce_is_rejected(client):
    """(4) Unknown nonce -> rejected (401)."""
    r = _submit(client, "nonexistent-nonce", _token("nonexistent-nonce"))
    assert r.status_code in (401, 403), r.text


def test_missing_nonce_field_is_rejected(client):
    """(5) Missing nonce field -> 401/403, not a pydantic 422."""
    nonce = _issue(client)
    r = client.post(
        "/console/step-up",
        json={
            "operation": OPERATION,
            "payload_hash": PAYLOAD_HASH,
            "step_up_token": _token(nonce),
            # nonce deliberately omitted
        },
    )
    assert r.status_code in (401, 403), r.text


def test_revert_then_pass_old_code_accepts_replay(client):
    """(6) Revert-then-pass: the pre-fix scheme (HMAC with no nonce, no consume)
    is now rejected; a same-token replay is rejected. Old code returned 200 for
    both, so this test fails on the old implementation."""
    # Old-scheme token: valid HMAC but no nonce binding -> must be rejected.
    nonce = _issue(client)
    old = _submit(client, nonce, _old_scheme_token())
    assert old.status_code in (401, 403), old.text

    # Replay even with a correctly bound token is rejected after first success.
    nonce2 = _issue(client)
    token2 = _token(nonce2)
    assert _submit(client, nonce2, token2).status_code == 200
    again = _submit(client, nonce2, token2)
    assert again.status_code in (401, 403), again.text