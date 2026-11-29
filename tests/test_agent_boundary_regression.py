"""Regression tests for the agent execution boundary (2026-11-04).

Static + dynamic audit of ``swarm_os/lib/mcp/filesystem.py`` and
``swarm_os/services/approval_registry.py`` found the boundary sound except for
one documented gap (secret files are not denied by name). These tests pin the
properties that must not regress:

1. The filesystem handler refuses to leave its root by ANY route:
   ``..`` traversal, an absolute path outside the root, and - the case that had
   no coverage before this file - a SYMLINK/JUNCTION inside the root pointing
   outside it. ``resolve_in_sandbox`` calls ``.resolve()`` before
   ``relative_to()``, which is what defeats the link; if that resolve is ever
   dropped, these tests fail.
2. An approval is bound to the exact tool + payload: mutating the payload after
   the pending action was created is denied, and the record is NOT burned, so a
   forged mismatch cannot destroy a legitimately pending approval.
3. A pending approval is single-use.

``test_dotenv_read_is_denied_by_name`` is a tracked KNOWN GAP, not a desired
property. It is ``xfail(strict=True)`` so it passes while the gap exists and
turns into a hard FAILURE the moment someone fixes it - which is the signal to
delete the marker and assert the fixed behaviour instead.

Nothing here touches the real ``.env``; every secret-shaped value is a dummy
written into ``tmp_path``.
"""

from __future__ import annotations

import os

import pytest

from swarm_os.lib.mcp.filesystem import filesystem_handler
from swarm_os.services import approval_registry as ar

DUMMY = "DUMMY_NOT_A_REAL_SECRET=abc123\n"


@pytest.fixture(autouse=True)
def _unconfined(monkeypatch):
    """`.env` sets these; they would confine the sandbox to the project root and
    make a tmp_path root unreachable before the containment logic is exercised."""
    monkeypatch.delenv("SWARM_WRITE_ROOT", raising=False)
    monkeypatch.delenv("SWARM_WORKSPACE_ROOT", raising=False)


@pytest.fixture()
def roots(tmp_path):
    inside = (tmp_path / "root").resolve()
    inside.mkdir()
    (inside / "ok.txt").write_text("hello\n", encoding="utf-8")
    (inside / "sub").mkdir()

    outside = (tmp_path / "outside").resolve()
    outside.mkdir()
    (outside / "secret.txt").write_text(DUMMY, encoding="utf-8")
    return inside, outside


# ---------------------------------------------------------------------------
# 1. Sandbox containment
# ---------------------------------------------------------------------------


def test_dotdot_traversal_is_refused(roots):
    inside, outside = roots
    res = filesystem_handler(
        {"operation": "read", "path": "../outside/secret.txt"}, inside
    )
    assert res.get("ok") is False
    assert "outside sandbox" in (res.get("error") or "").lower()
    assert DUMMY.strip() not in str(res)


def test_absolute_path_outside_root_is_refused(roots):
    inside, outside = roots
    res = filesystem_handler(
        {"operation": "read", "path": str(outside / "secret.txt")}, inside
    )
    assert res.get("ok") is False
    assert "outside sandbox" in (res.get("error") or "").lower()
    assert DUMMY.strip() not in str(res)


def test_symlink_directory_escape_is_refused(roots):
    """A link INSIDE the root that resolves outside it must not be a doorway."""
    inside, outside = roots
    link = inside / "sub" / "escape"
    try:
        os.symlink(outside, link, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("symlink creation is not permitted on this host")

    res = filesystem_handler({"operation": "read", "path": "sub/escape/secret.txt"}, inside)
    assert res.get("ok") is False, res
    assert "outside sandbox" in (res.get("error") or "").lower()
    assert DUMMY.strip() not in str(res)


def test_symlink_file_escape_is_refused(roots):
    inside, outside = roots
    link = inside / "sub" / "leak.txt"
    try:
        os.symlink(outside / "secret.txt", link)
    except (OSError, NotImplementedError):
        pytest.skip("symlink creation is not permitted on this host")

    res = filesystem_handler({"operation": "read", "path": str(link)}, inside)
    assert res.get("ok") is False, res
    assert DUMMY.strip() not in str(res)


def test_legitimate_read_inside_root_still_works(roots):
    """The containment must not be so strict that normal reads break."""
    inside, _ = roots
    res = filesystem_handler({"operation": "read", "path": "ok.txt"}, inside)
    assert res.get("ok") is True
    assert "hello" in res.get("content", "")


# ---------------------------------------------------------------------------
# 2. Approval binding (exact tool + payload)
# ---------------------------------------------------------------------------


def _fresh_registry(monkeypatch):
    reg = ar._Registry()
    monkeypatch.setattr(ar, "_REGISTRY", reg, raising=False)
    return reg


def test_mutated_payload_after_approval_is_denied(monkeypatch):
    """Approving `read a.txt` must not authorise `read .env`."""
    reg = _fresh_registry(monkeypatch)
    original = {"operation": "read", "path": "a.txt"}
    rec = reg.create(agent_id="agent", turn=1, tool="filesystem", action="read", payload=original)

    tampered = {"operation": "read", "path": "C:/Users/rober/.ssh/id_rsa"}
    assert (
        reg.consume(rec["pending_id"], expected_tool="filesystem", expected_payload=tampered)
        is None
    )


def test_mutated_tool_after_approval_is_denied(monkeypatch):
    reg = _fresh_registry(monkeypatch)
    payload = {"operation": "read", "path": "a.txt"}
    rec = reg.create(agent_id="agent", turn=1, tool="filesystem", action="read", payload=payload)

    assert reg.consume(rec["pending_id"], expected_tool="system", expected_payload=payload) is None


def test_mismatch_does_not_burn_the_real_pending_approval(monkeypatch):
    """A forged attempt must not be able to destroy the legitimate request."""
    reg = _fresh_registry(monkeypatch)
    payload = {"operation": "write", "path": "notes.txt", "content": "ok"}
    rec = reg.create(agent_id="agent", turn=1, tool="filesystem", action="write", payload=payload)

    assert reg.consume(
        rec["pending_id"], expected_tool="filesystem", expected_payload={"operation": "write", "path": "x"}
    ) is None

    # The genuine payload still consumes successfully.
    assert (
        reg.consume(rec["pending_id"], expected_tool="filesystem", expected_payload=payload)
        is not None
    )


def test_approval_is_single_use(monkeypatch):
    reg = _fresh_registry(monkeypatch)
    payload = {"operation": "read", "path": "a.txt"}
    rec = reg.create(agent_id="agent", turn=1, tool="filesystem", action="read", payload=payload)

    assert reg.consume(rec["pending_id"], expected_tool="filesystem", expected_payload=payload)
    assert (
        reg.consume(rec["pending_id"], expected_tool="filesystem", expected_payload=payload)
        is None
    )


def test_denied_pending_action_cannot_be_consumed(monkeypatch):
    reg = _fresh_registry(monkeypatch)
    payload = {"operation": "read", "path": "a.txt"}
    rec = reg.create(agent_id="agent", turn=1, tool="filesystem", action="read", payload=payload)

    assert reg.deny(rec["pending_id"]) is True
    assert (
        reg.consume(rec["pending_id"], expected_tool="filesystem", expected_payload=payload)
        is None
    )


# ---------------------------------------------------------------------------
# 3. Known gap, tracked
# ---------------------------------------------------------------------------


@pytest.mark.xfail(
    strict=True,
    reason=(
        "KNOWN GAP (2026-11-04): the filesystem handler has no secret-file "
        "deny-list, so '.env' is readable by name with no approval "
        "(filesystem/read is ALLOW). Fixing it should flip this test to XPASS."
    ),
)
def test_dotenv_read_is_denied_by_name(roots):
    inside, _ = roots
    (inside / ".env").write_text(DUMMY, encoding="utf-8")

    res = filesystem_handler({"operation": "read", "path": ".env"}, inside)
    assert res.get("ok") is False, "agent could read .env without approval"
