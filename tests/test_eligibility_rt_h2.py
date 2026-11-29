"""RT-H2: forgeable in-band verification in ``qwen_train/eligibility.py``.

A record that PRESENTS a ``verification``/``receipt`` claim must prove it
cryptographically: the anchor is an HMAC over the record's stable identity +
claimed outcome, keyed from the environment. Forged or unverifiable anchors
REJECT with ``REASON_FORGED_VERIFICATION`` (fail closed). Records with no
anchor keep the legacy outcome rule untouched.

Revert-then-pass: every rejection assertion below passes `(True, "")` on the
pre-fix code, which trusted the in-band ``outcome`` field directly.
"""

from __future__ import annotations

from unittest.mock import patch

import pytest

from qwen_train.eligibility import (
    AGENT_TRAJECTORY_SOURCE,
    REASON_FORGED_VERIFICATION,
    REASON_NOT_VERIFIED,
    VERIFIED_OUTCOME,
    hmac_for_record,
    is_eligible,
)

TEST_KEY = "rt-h2-test-key"


def _record(
    evidence_id: str,
    outcome: str,
    *,
    run_id: str = "run-1",
    **extra: object,
) -> dict[str, object]:
    record: dict[str, object] = {
        "evidence_id": evidence_id,
        "source": AGENT_TRAJECTORY_SOURCE,
        "outcome": outcome,
        "run_id": run_id,
    }
    record.update(extra)
    return record


# --- forge probes: fabricated anchors must reject, with or without a key ---


@pytest.mark.parametrize(
    "anchor_extra",
    [
        {"receipt": {"signature": "f" * 64, "hmac": "f" * 64}},
        {"receipt": {"hmac": "deadbeef"}},
        {"verification": {"hmac": "f" * 64, "evidence_ref": "eval/1"}},
        {"verification": {"hmac": "f" * 64}},
        {"receipt": {"signature": "not-a-real-signature"}},
    ],
)
def test_fabricated_anchor_is_rejected_with_key_configured(anchor_extra: dict) -> None:
    record = _record("evidence-forged", VERIFIED_OUTCOME, **anchor_extra)
    with patch.dict("os.environ", {"SWARM_ELIGIBILITY_VERIFY_KEY": TEST_KEY}):
        assert is_eligible(record, [record]) == (False, REASON_FORGED_VERIFICATION)


@pytest.mark.parametrize(
    "anchor_extra",
    [
        {"receipt": {"signature": "f" * 64}},
        {"verification": {"hmac": "f" * 64, "evidence_ref": "eval/1"}},
    ],
)
def test_fabricated_anchor_is_rejected_without_key(anchor_extra: dict) -> None:
    """Fail-closed: an anchor that cannot be verified (no key) never self-certifies."""
    record = _record("evidence-forged-nokey", VERIFIED_OUTCOME, **anchor_extra)
    assert is_eligible(record, [record]) == (False, REASON_FORGED_VERIFICATION)


# --- valid anchors: accepted only when the HMAC actually verifies ---


def test_valid_hmac_anchor_is_accepted_with_consistent_outcome() -> None:
    record = _record("evidence-signed", VERIFIED_OUTCOME, run_id="run-signed")
    with patch.dict("os.environ", {"SWARM_ELIGIBILITY_VERIFY_KEY": TEST_KEY}):
        anchor = hmac_for_record(record, TEST_KEY.encode("utf-8"))
        anchored = dict(record)
        anchored["verification"] = {"hmac": anchor, "evidence_ref": "eval/1"}
        assert is_eligible(anchored, [anchored]) == (True, "")


def test_valid_anchor_accepts_receipt_shape_with_swarm_receipt_key() -> None:
    """The documented PromptRepairer key (SWARM_RECEIPT_KEY) is honored."""
    record = _record("evidence-receipt", VERIFIED_OUTCOME, run_id="run-receipt")
    with patch.dict("os.environ", {"SWARM_RECEIPT_KEY": TEST_KEY}):
        anchor = hmac_for_record(record, TEST_KEY.encode("utf-8"))
        anchored = dict(record)
        anchored["receipt"] = {"signature": anchor}
        assert is_eligible(anchored, [anchored]) == (True, "")


def test_valid_anchor_with_inconsistent_outcome_is_rejected() -> None:
    """The anchor binds outcome: editing outcome after signing invalidates it."""
    record = _record("evidence-mutated", VERIFIED_OUTCOME, run_id="run-mutated")
    with patch.dict("os.environ", {"SWARM_ELIGIBILITY_VERIFY_KEY": TEST_KEY}):
        anchor = hmac_for_record(record, TEST_KEY.encode("utf-8"))
    anchored = dict(record)
    anchored["verification"] = {"hmac": anchor, "evidence_ref": "eval/1"}
    anchored["outcome"] = "aborted"
    with patch.dict("os.environ", {"SWARM_ELIGIBILITY_VERIFY_KEY": TEST_KEY}):
        assert is_eligible(anchored, [anchored]) == (False, REASON_FORGED_VERIFICATION)


def test_valid_anchor_replayed_onto_other_record_is_rejected() -> None:
    """The anchor binds identity: copying a signature to another record fails."""
    source = _record("evidence-source", VERIFIED_OUTCOME, run_id="run-source")
    with patch.dict("os.environ", {"SWARM_ELIGIBILITY_VERIFY_KEY": TEST_KEY}):
        anchor = hmac_for_record(source, TEST_KEY.encode("utf-8"))
    target = _record("evidence-target", VERIFIED_OUTCOME, run_id="run-target")
    target["verification"] = {"hmac": anchor, "evidence_ref": "eval/1"}
    with patch.dict("os.environ", {"SWARM_ELIGIBILITY_VERIFY_KEY": TEST_KEY}):
        assert is_eligible(target, [target]) == (False, REASON_FORGED_VERIFICATION)


def test_valid_anchor_with_non_completed_outcome_is_not_verified() -> None:
    """A VALID anchor authenticates the claim; the outcome rule still applies."""
    record = _record("evidence-aborted", "aborted", run_id="run-aborted")
    with patch.dict("os.environ", {"SWARM_ELIGIBILITY_VERIFY_KEY": TEST_KEY}):
        anchor = hmac_for_record(record, TEST_KEY.encode("utf-8"))
    anchored = dict(record)
    anchored["verification"] = {"hmac": anchor, "evidence_ref": "eval/1"}
    with patch.dict("os.environ", {"SWARM_ELIGIBILITY_VERIFY_KEY": TEST_KEY}):
        assert is_eligible(anchored, [anchored]) == (False, REASON_NOT_VERIFIED)


# --- no-anchor legacy behavior is unchanged ---


def test_no_anchor_legacy_record_behavior_unchanged() -> None:
    record = _record("evidence-legacy", VERIFIED_OUTCOME)
    assert is_eligible(record, [record]) == (True, "")
    failed = _record("evidence-legacy-failed", "aborted")
    assert is_eligible(failed, [failed]) == (False, REASON_NOT_VERIFIED)


def test_unrelated_verification_metadata_is_not_an_anchor() -> None:
    """Healing-style ``verification: {"verified": bool}`` is not a claim."""
    record = _record(
        "evidence-healing", VERIFIED_OUTCOME, verification={"verified": True}
    )
    assert is_eligible(record, [record]) == (True, "")