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

Additionally pins the staged `http-get-v1` runner at
`tools/opencode-maint/staging/http-get-v1/runner.mjs` and verifies generator
reproducibility.
"""

from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
OPENCODE = REPO / ".opencode"
RUNNER = OPENCODE / "tools" / "runner.mjs"
AGENTS = OPENCODE / "agents"

# The exact runner bytes the fleet executes after the round-9 root repair
# (allowlisted two-root selection: v-horseshoe-v2 default + oaep-v4-remediation,
# --root/RUNNER_ROOT override, containment, --list-roots). Re-pinned
# deliberately per this test's own procedure for an authorised change.
ACCEPTED_RUNNER_SHA256 = {
    "acd5e40a5f475a6e78461a70ec25a60699a81aba80aea0a06ffad64dfc8b878b",  # http-get-v1 + session_id_hash (pre-round-9)
    "6617d09738394c326156d76adf4c3253b6c70afe60d01a5384b64b87af6b9c22",  # round-9 root repair (current production)
}

# Staged runner at tools/opencode-maint/staging/http-get-v1/runner.mjs
# Now matches production runner exactly (generator is idempotent, uses template).
STAGED_RUNNER = REPO / "tools" / "opencode-maint" / "staging" / "http-get-v1" / "runner.mjs"
ACCEPTED_STAGED_RUNNER_SHA256 = "acd5e40a5f475a6e78461a70ec25a60699a81aba80aea0a06ffad64dfc8b878b"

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


def test_staged_runner_hash_pin():
    """Pin the staged http-get-v1 runner at tools/opencode-maint/staging/http-get-v1/runner.mjs.

    Skips cleanly when the staged file is absent (not in a clean checkout).
    """
    if not STAGED_RUNNER.exists():
        pytest.skip("staged runner absent in this checkout")
    actual = _sha(STAGED_RUNNER)
    assert actual == ACCEPTED_STAGED_RUNNER_SHA256, (
        f"staged runner bytes changed: {actual} != {ACCEPTED_STAGED_RUNNER_SHA256}. "
        "If this change is authorised, re-pin deliberately; do not delete this test."
    )


def test_staged_runner_matches_generator():
    """Verify the staged runner matches the generator output exactly.

    Runs the generator (stage_http_get.py) to produce runner bytes and compares
    to the staged runner file content. Fails if they don't match exactly.

    The generator is now template-based and works regardless of the production runner state.
    """
    if not STAGED_RUNNER.exists():
        pytest.skip("staged runner absent in this checkout")

    # Import the generator module
    gen_path = REPO / "tools" / "opencode-maint" / "stage_http_get.py"
    sys.path.insert(0, str(gen_path.parent))
    try:
        import stage_http_get as sg
    finally:
        sys.path.pop(0)

    generated = sg.build_runner()
    staged = STAGED_RUNNER.read_bytes()

    assert generated == staged, (
        "staged runner diverges from generator output. "
        "Re-run the generator to update the staged file, or investigate the divergence."
    )
