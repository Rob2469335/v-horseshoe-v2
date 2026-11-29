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

import hashlib
import hmac
import json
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


def _receipt_sig(receipt: dict, key: str = TEST_KEY) -> str:
    """Repairer canonical-JSON HMAC over a receipt dict (reimplemented locally).

    Mirrors ``prompt_repairer._sign_receipt`` so the producer shape used in
    these tests matches the real ``eval_res["receipt"]`` +
    ``eval_res["receipt_sig"]`` writer.
    """
    body = json.dumps(receipt, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hmac.new(key.encode("utf-8"), body.encode("utf-8"), hashlib.sha256).hexdigest()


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


# --- RT-H2 (round 6): PromptRepairer producer shape (receipt + receipt_sig) ---


def _producer_receipt() -> dict:
    """A receipt shaped like the real producer's ``eval_res["receipt"]``."""
    return {
        "eval_id": "eval-1",
        "candidate_id": "cand-1",
        "state_hash": "def" * 64,
        "evaluator_id": "benchmark-evaluator",
        "evaluator_version": "1",
        "pass": True,
    }


def _producer_record(receipt: dict, sig: str, run_id: str = "run-producer") -> dict:
    """A record with the producer's envelope: receipt + sibling receipt_sig.

    The record carries the receipt's ``candidate_id`` so the receipt-kind
    claim has a mappable identity to bind to (RT-H2 round 10 replay binding);
    in production that identity lives on the candidate/trajectory record
    (top level or inside ``content``).
    """
    record = _record("evidence-producer", VERIFIED_OUTCOME, run_id=run_id)
    record["eval_result"] = {"receipt": receipt, "receipt_sig": sig}
    for field in ("candidate_id", "evaluation_id", "state_hash"):
        if receipt.get(field):
            record[field] = receipt[field]
    return record


def test_producer_shape_receipt_and_receipt_sig_accepted_when_correctly_signed() -> None:
    """The real producer writes a receipt dict + sibling receipt_sig; a correctly
    signed pair must be eligible (RT-H2 production-shape gap, previously rejected
    as FORGED because no in-receipt signature existed)."""
    receipt = _producer_receipt()
    record = _producer_record(receipt, _receipt_sig(receipt))
    with patch.dict("os.environ", {"SWARM_ELIGIBILITY_VERIFY_KEY": TEST_KEY}):
        assert is_eligible(record, [record]) == (True, "")


def test_producer_shape_accepted_with_swarm_receipt_key() -> None:
    """The repairer's own key (SWARM_RECEIPT_KEY) is honored for sibling sigs."""
    receipt = _producer_receipt()
    record = _producer_record(receipt, _receipt_sig(receipt))
    with patch.dict("os.environ", {"SWARM_RECEIPT_KEY": TEST_KEY}):
        assert is_eligible(record, [record]) == (True, "")


def test_producer_shape_forged_receipt_sig_rejected() -> None:
    """A sibling receipt_sig that is not the real HMAC must reject."""
    receipt = _producer_receipt()
    record = _producer_record(receipt, "f" * 64)
    with patch.dict("os.environ", {"SWARM_ELIGIBILITY_VERIFY_KEY": TEST_KEY}):
        assert is_eligible(record, [record]) == (False, REASON_FORGED_VERIFICATION)


def test_producer_shape_mutated_receipt_content_rejected() -> None:
    """Editing the receipt dict after signing must invalidate the sibling sig."""
    receipt = _producer_receipt()
    sig = _receipt_sig(receipt)
    mutated = dict(receipt)
    mutated["pass"] = False
    record = _producer_record(mutated, sig)
    with patch.dict("os.environ", {"SWARM_ELIGIBILITY_VERIFY_KEY": TEST_KEY}):
        assert is_eligible(record, [record]) == (False, REASON_FORGED_VERIFICATION)


def test_producer_shape_receipt_sig_reused_across_records_rejected() -> None:
    """A receipt_sig is bound to its receipt dict: replaying it onto another
    record whose envelope carries a different receipt content must reject."""
    receipt_a = _producer_receipt()
    sig = _receipt_sig(receipt_a)
    receipt_b = dict(receipt_a)
    receipt_b["candidate_id"] = "cand-other"
    record_b = _producer_record(receipt_b, sig, run_id="run-other")
    with patch.dict("os.environ", {"SWARM_ELIGIBILITY_VERIFY_KEY": TEST_KEY}):
        assert is_eligible(record_b, [record_b]) == (
            False,
            REASON_FORGED_VERIFICATION,
        )


# --- RT-H2 (round 10): receipt-kind claims bind to the carrying record ---


def test_genuine_receipt_replayed_onto_forged_record_with_different_identity_rejected() -> None:
    """THE replay vector: a genuine receipt from candidate A pasted onto a
    FORGED record that claims a DIFFERENT identity must reject — the receipt
    HMAC verifies, but the identity binding fails."""
    receipt = _producer_receipt()  # candidate_id "cand-1"
    sig = _receipt_sig(receipt)
    forged = _producer_record(receipt, sig, run_id="run-forged")
    forged["candidate_id"] = "cand-forged-other"  # claims a different candidate
    with patch.dict("os.environ", {"SWARM_ELIGIBILITY_VERIFY_KEY": TEST_KEY}):
        assert is_eligible(forged, [forged]) == (
            False,
            REASON_FORGED_VERIFICATION,
        )


def test_genuine_receipt_replayed_onto_record_without_identity_rejected() -> None:
    """A genuine receipt pasted onto a record that carries NO mappable identity
    field at all must reject — no binding can be established (fail closed)."""
    receipt = _producer_receipt()
    sig = _receipt_sig(receipt)
    record = _record("evidence-noid", VERIFIED_OUTCOME, run_id="run-noid")
    record["eval_result"] = {"receipt": receipt, "receipt_sig": sig}
    with patch.dict("os.environ", {"SWARM_ELIGIBILITY_VERIFY_KEY": TEST_KEY}):
        assert is_eligible(record, [record]) == (
            False,
            REASON_FORGED_VERIFICATION,
        )


def test_receipt_with_no_mappable_identity_rejected_even_with_valid_hmac() -> None:
    """A correctly-signed receipt whose identity fields have NO counterpart on
    the record must reject: a valid signature proves the receipt is genuine,
    but nothing binds it to THIS record."""
    receipt = {
        "pass": True,
        "harness": {"kind": "benchmark"},
        "evaluator_id": "benchmark-evaluator",
    }  # no identity fields the record could carry
    record = _producer_record(receipt, _receipt_sig(receipt), run_id="run-bare")
    with patch.dict("os.environ", {"SWARM_ELIGIBILITY_VERIFY_KEY": TEST_KEY}):
        assert is_eligible(record, [record]) == (
            False,
            REASON_FORGED_VERIFICATION,
        )


def test_receipt_identity_matching_record_accepted_case_insensitively() -> None:
    """A receipt whose identity fields match the record's (case-insensitively)
    is accepted — this is the valid web the binding is meant to preserve."""
    receipt = _producer_receipt()
    record = _producer_record(receipt, _receipt_sig(receipt), run_id="run-match")
    record["candidate_id"] = "CAND-1"  # different case, same identity
    with patch.dict("os.environ", {"SWARM_ELIGIBILITY_VERIFY_KEY": TEST_KEY}):
        assert is_eligible(record, [record]) == (True, "")


def test_receipt_identity_binds_through_content_envelope() -> None:
    """Production records carry identity inside ``content``; a receipt binding
    against a content-carried field must work the same way."""
    receipt = _producer_receipt()
    record = _record("evidence-content", VERIFIED_OUTCOME, run_id="run-content")
    record["content"] = {"candidate_id": receipt["candidate_id"]}
    record["eval_result"] = {"receipt": receipt, "receipt_sig": _receipt_sig(receipt)}
    with patch.dict("os.environ", {"SWARM_ELIGIBILITY_VERIFY_KEY": TEST_KEY}):
        assert is_eligible(record, [record]) == (True, "")
        # ...and a content identity that disagrees rejects (no top-level cover).
        record["content"]["candidate_id"] = "cand-other"
        assert is_eligible(record, [record]) == (
            False,
            REASON_FORGED_VERIFICATION,
        )


def test_producer_shape_fails_closed_without_key() -> None:
    """A sibling receipt claim cannot self-certify when no key is configured."""
    receipt = _producer_receipt()
    record = _producer_record(receipt, _receipt_sig(receipt))
    assert is_eligible(record, [record]) == (False, REASON_FORGED_VERIFICATION)


def test_content_digest_binds_record_content_beyond_identity_and_outcome() -> None:
    """RT-H2 round 6: the anchor must bind record CONTENT, not just identity.

    Two records with the SAME identity and outcome but different content must
    not share a valid anchor — an anchor minted for one must reject the other.
    """
    record_a = _record(
        "evidence-a", VERIFIED_OUTCOME, run_id="run-content", detail="payload-A"
    )
    record_b = _record(
        "evidence-b", VERIFIED_OUTCOME, run_id="run-content", detail="payload-B"
    )
    with patch.dict("os.environ", {"SWARM_ELIGIBILITY_VERIFY_KEY": TEST_KEY}):
        anchor = hmac_for_record(record_a, TEST_KEY.encode("utf-8"))
        anchored_b = dict(record_b)
        anchored_b["verification"] = {"hmac": anchor, "evidence_ref": "eval/1"}
        assert is_eligible(anchored_b, [anchored_b]) == (
            False,
            REASON_FORGED_VERIFICATION,
        )
        # Same content still verifies.
        anchored_a = dict(record_a)
        anchored_a["verification"] = {"hmac": anchor, "evidence_ref": "eval/1"}
        assert is_eligible(anchored_a, [anchored_a]) == (True, "")


def test_no_anchor_path_is_byte_identical_legacy() -> None:
    """The no-anchor path keeps the legacy outcome rule exactly as before."""
    record = _record("evidence-legacy2", VERIFIED_OUTCOME)
    assert is_eligible(record, [record]) == (True, "")
    failed = _record("evidence-legacy2-failed", "aborted")
    assert is_eligible(failed, [failed]) == (False, REASON_NOT_VERIFIED)


def test_module_docstring_documents_producer_receipt_shape() -> None:
    """Docstring consistency: the module documents BOTH in-record anchors and
    the PromptRepairer sibling receipt_sig producer shape it now verifies."""
    import inspect

    from qwen_train import eligibility

    doc = inspect.getdoc(eligibility)
    assert "PromptRepairer producer shape" in doc
    assert "receipt_sig" in doc
    assert "canonical-JSON HMAC" in doc
    assert "REASON_FORGED_VERIFICATION" in doc or "forged" in doc