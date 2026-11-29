"""Hash-pin the bounded runner that read-only agents actually execute.

Why this exists: `tests/test_opencode_agent_config.py` pins a runner at
`%TEMP%\\opencode\\oaep-phase1\\tools\\runner.mjs` with `PINNED_RUNNER_SHA256 = None`.
That is NOT the file the project agents invoke. The project agents invoke
`.opencode/tools/runner.mjs`, which had no pin and no test.

A read-only agent executing an unverified script is a supply-chain hole: the script is
the security boundary for `researcher`, `architect`, `reviewer`, `security-reviewer`.
Pinning its SHA-256 makes tampering detectable. It does not prevent a shell-capable
agent from rewriting the file; it makes the rewrite fail this test until deliberately
re-pinned.

Skips cleanly when `.opencode/**` is absent (untracked; not in a clean checkout).
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
OPENCODE = REPO / ".opencode"
RUNNER = OPENCODE / "tools" / "runner.mjs"
AGENTS = OPENCODE / "agents"

# The exact runner bytes provisioned on 2026-11-19 (22,936 bytes), plus the
# `http-get-v1` staged bytes (27,122 bytes). Exactly one of these must match.
# After the owner applies `http-get-v1`, delete the pre-migration hash.
ACCEPTED_RUNNER_SHA256 = {
    "830ecff3044540456ee2ca0e83e3566d3c8cee71a08d192d04259ee0a54ade5c",  # pre-migration
    "61c481db51255fe85e6878a1559a5c52e026ff8039eba2e93f84c70be2298b6a",  # http-get-v1
}

pytestmark = pytest.mark.skipif(
    not RUNNER.exists(), reason=".opencode/** is untracked and absent in this checkout"
)


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def verify_hash(path: Path, expected: str) -> bool:
    """Fail-closed verifier: absent file or mismatch => False."""
    if not path.is_file():
        return False
    return _sha(path) == expected.lower()


def test_executed_runner_matches_pin():
    actual = _sha(RUNNER)
    assert actual in ACCEPTED_RUNNER_SHA256, (
        f"runner bytes changed: {actual} is not an accepted hash. "
        "If this change is authorised, re-pin deliberately; do not delete this test."
    )


def test_verify_hash_detects_tampering(tmp_path):
    p = tmp_path / "runner.mjs"
    p.write_bytes(b"original")
    good = _sha(p)
    assert verify_hash(p, good) is True
    p.write_bytes(b"tampered")
    assert verify_hash(p, good) is False
    assert verify_hash(tmp_path / "absent.mjs", good) is False


def test_readonly_agents_reference_the_pinned_runner():
    """The read-only roles that execute a runner must point at the pinned path."""
    expected_form = ".opencode/tools/runner.mjs"
    offenders = []
    for agent in ("researcher", "reviewer", "security-reviewer", "architect", "tester"):
        f = AGENTS / f"{agent}.md"
        if not f.exists():
            continue
        txt = f.read_text(encoding="utf-8")
        if "runner.mjs" in txt and expected_form not in txt.replace("\\", "/"):
            offenders.append(agent)
    assert not offenders, f"agents reference an unpinned/other runner: {offenders}"
