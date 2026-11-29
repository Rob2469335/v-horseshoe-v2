# swarm_os/api/console_auth.py
# Console bootstrap/session/step-up endpoints
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import secrets
import threading
import time
from typing import Any

from fastapi import APIRouter, Header, HTTPException, Request, Response
from pydantic import BaseModel, Field

from swarm_os.api.dependencies import _api_keys
from swarm_os.lib.paths import project_root

log = logging.getLogger(__name__)

router = APIRouter(prefix="/console", tags=["console"])

# Storage paths
BOOTSTRAP_FILE = project_root() / "data" / "console_bootstrap.jsonl"
SESSIONS_FILE = project_root() / "data" / "console_sessions.jsonl"

# Constants
BOOTSTRAP_EXPIRY_SECONDS = 600  # 10 minutes
SESSION_EXPIRY_SECONDS = 3600  # 1 hour
SESSION_MAX_LIFETIME_SECONDS = 86400  # 24 hours
MAX_ACTIVE_BOOTSTRAP_CODES = 5
STEP_UP_EXPIRY_SECONDS = 300  # 5 minutes
# Upper bound on the in-memory single-use challenge store (RT-G1 round 6):
# challenges are minted by an unauthenticated GET/POST, so the store must be
# capped — expired challenges are purged and, past the cap, the oldest live
# challenges are evicted to make room.
STEP_UP_CHALLENGE_MAX = 10_000

# In-memory single-use step-up challenge store (RT-G1): nonce -> challenge.
# Challenges expire, are bound to an operation+payload_hash, and are consumed on
# first successful use so a captured token cannot be replayed. In-memory by
# design: process restart invalidates all outstanding challenges (fail-closed).
_STEP_UP_CHALLENGES: dict[str, dict[str, Any]] = {}
_STEP_UP_CHALLENGES_LOCK = threading.Lock()


class BootstrapRequest(BaseModel):
    code: str = Field(..., min_length=1)


class StepUpRequest(BaseModel):
    operation: str = Field(..., min_length=1)
    payload_hash: str = Field(..., min_length=1)
    step_up_token: str = Field(..., min_length=1)
    # Optional at the schema level so a missing nonce is rejected with 401/403
    # in the handler (RT-G1) rather than surfacing as a pydantic 422.
    nonce: str | None = None


class StepUpChallengeResponse(BaseModel):
    challenge: str


class StepUpChallengeRequest(BaseModel):
    operation: str = Field(..., min_length=1)
    payload_hash: str = Field(..., min_length=1)


def _ensure_storage():
    """Ensure storage directory exists."""
    BOOTSTRAP_FILE.parent.mkdir(parents=True, exist_ok=True)


def _hash_code(code: str) -> str:
    """Return SHA256 hash of bootstrap code."""
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


def _hash_payload(payload: str) -> str:
    """Return SHA256 hash of payload."""
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _generate_bootstrap_code() -> str:
    """Generate a high-entropy bootstrap code."""
    return f"BS-{secrets.token_urlsafe(32)}"


def _generate_session_id() -> str:
    """Generate a random session ID."""
    return secrets.token_urlsafe(32)


def _generate_csrf_secret() -> str:
    """Generate a CSRF secret."""
    return secrets.token_urlsafe(32)


def _read_bootstrap_codes() -> list[dict[str, Any]]:
    """Read all bootstrap codes from storage."""
    if not BOOTSTRAP_FILE.exists():
        return []
    codes = []
    try:
        for line in BOOTSTRAP_FILE.read_text(encoding="utf-8").strip().split("\n"):
            if line.strip():
                codes.append(json.loads(line))
    except Exception as e:
        log.warning("Failed to read bootstrap codes: %s", e)
    return codes


def _write_bootstrap_codes(codes: list[dict[str, Any]]) -> None:
    """Write bootstrap codes to storage atomically."""
    _ensure_storage()
    import tempfile
    import os

    with tempfile.NamedTemporaryFile(
        mode="w", dir=BOOTSTRAP_FILE.parent, delete=False, suffix=".tmp", encoding="utf-8"
    ) as tmp:
        for code in codes:
            tmp.write(json.dumps(code) + "\n")
        tmp_path = tmp.name
    os.replace(tmp_path, BOOTSTRAP_FILE)


def _read_sessions() -> list[dict[str, Any]]:
    """Read all sessions from storage."""
    if not SESSIONS_FILE.exists():
        return []
    sessions = []
    try:
        for line in SESSIONS_FILE.read_text(encoding="utf-8").strip().split("\n"):
            if line.strip():
                sessions.append(json.loads(line))
    except Exception as e:
        log.warning("Failed to read sessions: %s", e)
    return sessions


def _write_sessions(sessions: list[dict[str, Any]]) -> None:
    """Write sessions to storage atomically."""
    _ensure_storage()
    import tempfile
    import os

    with tempfile.NamedTemporaryFile(
        mode="w", dir=SESSIONS_FILE.parent, delete=False, suffix=".tmp", encoding="utf-8"
    ) as tmp:
        for session in sessions:
            tmp.write(json.dumps(session) + "\n")
        tmp_path = tmp.name
    os.replace(tmp_path, SESSIONS_FILE)


def _cleanup_expired_bootstrap_codes(codes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Remove expired and used bootstrap codes."""
    now = time.time()
    return [
        c
        for c in codes
        if not c.get("used", False) and c.get("expires", 0) > now
    ]


def _cleanup_expired_sessions(sessions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Remove expired and revoked sessions."""
    now = time.time()
    return [
        s
        for s in sessions
        if not s.get("revoked", False) and s.get("expires", 0) > now
    ]


def _get_session_from_cookie(request: Request) -> dict[str, Any] | None:
    """Extract and validate session from HttpOnly cookie.

    Expiry enforcement (round 6): the read path runs the same expiry cleanup
    used everywhere else, so an expired session is rejected here — it is
    never returned to a caller that would then extend or reuse it.
    """
    session_cookie = request.cookies.get("sess") or request.cookies.get("__Host-sess")
    if not session_cookie:
        return None

    try:
        session_id = session_cookie
    except Exception:
        return None

    sessions = _cleanup_expired_sessions(_read_sessions())
    for session in sessions:
        if session.get("session_id") == session_id:
            return session
    return None


def _set_session_cookies(response: Response, session_id: str, csrf_token: str) -> None:
    """Set HttpOnly session and CSRF cookies."""
    # Session cookie
    response.set_cookie(
        key="sess",
        value=session_id,
        httponly=True,
        secure=False,  # HTTP loopback; use __Host- prefix on HTTPS
        samesite="lax",
        path="/",
        max_age=SESSION_EXPIRY_SECONDS,
    )
    # CSRF cookie (SameSite=Strict for CSRF protection)
    response.set_cookie(
        key="csrf_token",
        value=csrf_token,
        httponly=True,
        secure=False,
        samesite="strict",
        path="/",
        max_age=SESSION_EXPIRY_SECONDS,
    )


def _clear_session_cookies(response: Response) -> None:
    """Clear session and CSRF cookies."""
    response.set_cookie(key="sess", value="", max_age=0, path="/", httponly=True, samesite="lax")
    response.set_cookie(
        key="csrf_token", value="", max_age=0, path="/", httponly=True, samesite="strict"
    )


def _verify_csrf_token(session: dict[str, Any], csrf_token: str | None) -> bool:
    """Verify CSRF token against session secret."""
    if not csrf_token:
        return False
    session_secret = session.get("csrf_secret", "")
    if not session_secret:
        return False
    # Simple HMAC-like verification: token should be derived from session_secret
    # In production, use proper HMAC. For now, we use the stored csrf_token directly.
    expected_token = session.get("csrf_token", "")
    return secrets.compare_digest(csrf_token, expected_token)


@router.post("/bootstrap")
async def bootstrap_session(request: BootstrapRequest, response: Response) -> dict[str, Any]:
    """
    Validate CLI bootstrap code and create a console session.

    Returns session_id and sets HttpOnly cookies.
    """
    code = request.code.strip()
    if not code.startswith("BS-"):
        raise HTTPException(status_code=401, detail="Invalid bootstrap code format")

    codes = _read_bootstrap_codes()
    codes = _cleanup_expired_bootstrap_codes(codes)

    code_hash = _hash_code(code)
    found = None
    for c in codes:
        if c.get("code_hash") == code_hash:
            found = c
            break

    if not found:
        raise HTTPException(status_code=401, detail="Invalid or expired bootstrap code")

    if found.get("used", False):
        raise HTTPException(status_code=401, detail="Bootstrap code already used")

    # Mark code as used
    found["used"] = True
    _write_bootstrap_codes(codes)

    # Create new session
    session_id = _generate_session_id()
    csrf_secret = _generate_csrf_secret()
    csrf_token = secrets.token_urlsafe(32)  # Derived from secret in production

    now = time.time()
    session = {
        "session_id": session_id,
        "created": now,
        "expires": now + SESSION_EXPIRY_SECONDS,
        "max_expires": now + SESSION_MAX_LIFETIME_SECONDS,
        "csrf_secret": csrf_secret,
        "csrf_token": csrf_token,
        "scope": "console",
        "revoked": False,
    }

    sessions = _read_sessions()
    sessions.append(session)
    _write_sessions(sessions)

    # Set cookies
    _set_session_cookies(response, session_id, csrf_token)

    log.info("Console session created: %s", session_id[:8])
    return {"session_id": session_id}


@router.post("/session/refresh")
async def refresh_session(
    request: Request,
    response: Response,
    x_csrf_token: str | None = Header(default=None, alias="X-CSRF-Token"),
) -> dict[str, Any]:
    """
    Refresh console session (sliding window expiry) with CSRF verification.
    """
    session = _get_session_from_cookie(request)
    if not session:
        raise HTTPException(status_code=401, detail="No valid session")

    if session.get("revoked", False):
        raise HTTPException(status_code=401, detail="Session revoked")

    # Expiry check on the refresh path (round 6): a session that expired
    # between the read and this handler must not be extended.
    if session.get("expires", 0) <= time.time():
        raise HTTPException(status_code=401, detail="Session expired")

    # Verify CSRF token
    if not _verify_csrf_token(session, x_csrf_token):
        raise HTTPException(status_code=403, detail="Invalid CSRF token")

    # Extend expiry (sliding window, capped at max lifetime)
    now = time.time()
    new_expires = min(now + SESSION_EXPIRY_SECONDS, session.get("max_expires", now + SESSION_MAX_LIFETIME_SECONDS))
    session["expires"] = new_expires

    # Rotate CSRF token
    new_csrf_token = secrets.token_urlsafe(32)
    session["csrf_token"] = new_csrf_token

    # Update storage
    sessions = _read_sessions()
    for i, s in enumerate(sessions):
        if s.get("session_id") == session["session_id"]:
            sessions[i] = session
            break
    _write_sessions(sessions)

    # Set new cookies
    _set_session_cookies(response, session["session_id"], new_csrf_token)

    return {"session_id": session["session_id"], "csrf_token": new_csrf_token}


@router.delete("/session")
async def logout(request: Request, response: Response) -> dict[str, str]:
    """Revoke console session and clear cookies."""
    session = _get_session_from_cookie(request)
    if session:
        sessions = _read_sessions()
        for s in sessions:
            if s.get("session_id") == session["session_id"]:
                s["revoked"] = True
                break
        _write_sessions(sessions)
        log.info("Console session revoked: %s", session["session_id"][:8])

    _clear_session_cookies(response)
    return {"status": "logged out"}


def _purge_expired_step_up_challenges() -> None:
    """Remove expired step-up challenges (caller holds the lock)."""
    now = time.time()
    for nonce in [n for n, c in _STEP_UP_CHALLENGES.items()
                  if c.get("expires_at", 0) <= now]:
        del _STEP_UP_CHALLENGES[nonce]


def _issue_step_up_challenge(operation: str, payload_hash: str) -> str:
    """Create a single-use, expiring challenge bound to operation+payload_hash.

    The store is capped: expired challenges are purged first, then the oldest
    live challenges past ``STEP_UP_CHALLENGE_MAX`` are evicted so an
    unauthenticated caller cannot grow the in-memory store without bound.
    """
    nonce = secrets.token_urlsafe(24)
    with _STEP_UP_CHALLENGES_LOCK:
        _purge_expired_step_up_challenges()
        while len(_STEP_UP_CHALLENGES) >= STEP_UP_CHALLENGE_MAX:
            # Evict the oldest live challenge (earliest issue order — dict
            # preserves insertion order, so the first key is the oldest).
            oldest_nonce = next(iter(_STEP_UP_CHALLENGES))
            del _STEP_UP_CHALLENGES[oldest_nonce]
        _STEP_UP_CHALLENGES[nonce] = {
            "operation": operation.strip(),
            "payload_hash": payload_hash.strip(),
            "expires_at": time.time() + STEP_UP_EXPIRY_SECONDS,
            "consumed": False,
        }
    return nonce


def _validate_and_consume_step_up_challenge(
    nonce: str, operation: str, payload_hash: str, signature: bytes, expected: bytes
) -> None:
    """Atomically validate AND consume a step-up challenge (single lock).

    RT-G1 (round 6): the previous split — validate under one lock, then
    consume under a second lock (lines 377-407) — left a race where two
    concurrent requests with one valid token could BOTH pass validation and
    BOTH consume, granting two authorizations. Here validation (unknown /
    expired / already-consumed / mis-bound) and consumption are decided in a
    SINGLE lock acquisition; the signature is also checked inside the same
    critical section, so exactly one concurrent double-submit succeeds.
    Raises 401/403 on failure.
    """
    now = time.time()
    with _STEP_UP_CHALLENGES_LOCK:
        challenge = _STEP_UP_CHALLENGES.get(nonce)
        if challenge is None:
            raise HTTPException(status_code=401, detail="Unknown or expired step-up challenge")
        if challenge["expires_at"] <= now:
            del _STEP_UP_CHALLENGES[nonce]
            raise HTTPException(status_code=401, detail="Step-up challenge expired")
        if challenge["consumed"]:
            raise HTTPException(status_code=401, detail="Step-up challenge already consumed")
        if challenge["operation"] != operation or challenge["payload_hash"] != payload_hash:
            raise HTTPException(
                status_code=403,
                detail="Step-up challenge not bound to this operation/payload",
            )
        if not hmac.compare_digest(signature, expected):
            raise HTTPException(status_code=403, detail="Invalid step-up token")
        # Only now, inside the same critical section, mark the challenge used.
        challenge["consumed"] = True


@router.post("/step-up")
async def step_up(request: StepUpRequest) -> dict[str, Any]:
    """
    Validate CLI step-up token for high-impact operations.

    The step-up token is
    ``STEPUP-<base64url(hmac_sha256(admin_key, "operation:payload_hash:nonce"))>``
    where ``nonce`` MUST have been issued by ``POST /console/step-up/challenge``,
    be unexpired and unconsumed (RT-G1). Verification consumes the challenge, so
    replaying the same token — or reusing the same nonce — is rejected.
    """
    operation = request.operation.strip()
    payload_hash = request.payload_hash.strip()
    step_up_token = request.step_up_token.strip()
    nonce = (request.nonce or "").strip()

    if not step_up_token.startswith("STEPUP-"):
        raise HTTPException(status_code=401, detail="Invalid step-up token format")

    if not nonce:
        raise HTTPException(status_code=401, detail="Step-up nonce required")

    # Get admin key for verification
    keys = _api_keys()
    admin_key = keys.get("admin")
    if not admin_key:
        raise HTTPException(status_code=503, detail="Admin key not configured")

    # Extract signature from token
    signature_b64 = step_up_token[7:]  # Remove "STEPUP-" prefix
    try:
        signature = hmac_digest_from_b64(signature_b64)
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid step-up token encoding")

    # Recompute expected signature: HMAC(admin_key, operation + payload_hash + nonce)
    message = f"{operation}:{payload_hash}:{nonce}".encode("utf-8")
    expected = hmac.new(admin_key.encode("utf-8"), message, hashlib.sha256).digest()

    # RT-G1 replay protection: validation AND consumption are atomic under a
    # single lock (including the signature check), so a concurrent double-submit
    # with one valid token can never grant two authorizations.
    _validate_and_consume_step_up_challenge(nonce, operation, payload_hash, signature, expected)

    log.info("Step-up authorized for operation: %s", operation)
    return {"authorized": True, "operation": operation}


def hmac_digest_from_b64(signature_b64: str) -> bytes:
    """Decode a URL-safe base64 HMAC digest (padding-tolerant)."""
    import base64

    pad = "=" * (-len(signature_b64) % 4)
    return base64.urlsafe_b64decode(signature_b64 + pad)


@router.get("/step-up/challenge")
async def get_step_up_challenge(
    operation: str, payload_hash: str
) -> StepUpChallengeResponse:
    """
    Get a step-up challenge for the given operation and payload (legacy shape).

    Returns ``{challenge: "<nonce>"}`` where the challenge IS the single-use
    nonce, now stored server-side (RT-G1). The CLI uses it to compute
    ``HMAC(admin_key, "operation:payload_hash:nonce")`` and submits the token
    with the same nonce to ``POST /console/step-up``.
    """
    nonce = _issue_step_up_challenge(operation, payload_hash)
    return StepUpChallengeResponse(challenge=nonce)


@router.post("/step-up/challenge")
async def create_step_up_challenge(request: StepUpChallengeRequest) -> dict[str, Any]:
    """
    Issue a single-use step-up challenge nonce bound to an operation and payload.

    Returns ``{nonce, expires_in_s: 300}``. The caller computes
    ``HMAC(admin_key, "operation:payload_hash:nonce")`` and submits it to
    ``POST /console/step-up``; the nonce is consumed on first successful use.
    """
    nonce = _issue_step_up_challenge(request.operation, request.payload_hash)
    return {"nonce": nonce, "expires_in_s": STEP_UP_EXPIRY_SECONDS}