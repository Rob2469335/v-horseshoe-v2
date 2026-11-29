"""Pure eligibility gates for evidence-derived training candidates.

Only verified agent-trajectory records are eligible for training. A run that
contains both a successful and an unsuccessful record is excluded in full, so a
later failure cannot leave a partial training candidate behind.

This module deliberately does not apply ``PromptRepairer.MIN_EVIDENCE_RUNS``
(3) or ``MIN_EVIDENCE_TASKS`` (2). Those are lesson-promotion thresholds for
independent runs and task diversity; applying them to individual training
trajectories would incorrectly empty the dataset.

The module has no file/network I/O and does not import ``swarm_os``. Evidence
identity mirrors ``swarm_os/services/prompt_repairer.py::_evidence_key``
(lines 905-920): prefer a non-empty ``rollout_id``, then ``run_id``, otherwise
return an empty identity. The rule is reimplemented here to avoid importing
the repairer's production store and its import-time side effects.

Verification anchors (RT-H2): a record that PRESENTS a ``verification`` or
``receipt`` claim is not trusted on the claim's word. The anchor must be a
valid HMAC over the record's stable identity and claimed outcome, keyed from
the environment; an invalid, forged, or unverifiable anchor rejects the record
(``REASON_FORGED_VERIFICATION``) and a missing key fails closed. Records with
no anchor keep the legacy outcome rule exactly as before.
"""

from __future__ import annotations

import hashlib
import hmac
import os
from collections.abc import Mapping, Sequence
from typing import Any

AGENT_TRAJECTORY_SOURCE = "agent_trajectory"
VERIFIED_OUTCOME = "completed"

REASON_NOT_TRAJECTORY = "not_trajectory"
REASON_NOT_VERIFIED = "not_verified"
REASON_NO_RUN_IDENTITY = "no_run_identity"
REASON_RUN_HAS_FAILURE = "run_has_failure"
REASON_FORGED_VERIFICATION = "forged_verification"

# Anchor trust parameters. Key material lives ONLY in the environment, never
# generated and never stored beside record state, mirroring
# ``swarm_os/services/prompt_repairer.py::_receipt_key`` (lines 181-196).
_VERIFY_KEY_ENV = "SWARM_ELIGIBILITY_VERIFY_KEY"
_RECEIPT_KEY_ENV = "SWARM_RECEIPT_KEY"


def run_key(record: Mapping[str, Any]) -> str:
    """Return the stable run identity for an evidence record."""
    rollout_id = str(record.get("rollout_id") or "").strip()
    if rollout_id:
        return rollout_id
    run_id = str(record.get("run_id") or "").strip()
    if run_id:
        return run_id
    return ""


def _verification_key() -> bytes | None:
    """Trusted anchor key from the environment, else None (FAILS CLOSED).

    Prefers ``SWARM_ELIGIBILITY_VERIFY_KEY`` and falls back to
    ``SWARM_RECEIPT_KEY`` so receipts minted by the PromptRepairer's documented
    scheme verify unchanged. With no key configured, a record that presents an
    anchor cannot prove it and is rejected.
    """
    for name in (_VERIFY_KEY_ENV, _RECEIPT_KEY_ENV):
        value = os.environ.get(name)
        if value:
            return value.encode("utf-8")
    return None


def hmac_for_record(record: Mapping[str, Any], key: bytes) -> str:
    """HMAC-SHA256 over the record's stable identity and claimed outcome.

    Payload is ``<run_key>|<outcome>`` so the signature binds the outcome
    claim to the identity that carries it: replaying a signature onto another
    record, or editing the outcome after signing, invalidates the anchor.
    """
    payload = f"{run_key(record)}|{str(record.get('outcome') or '')}"
    return hmac.new(key, payload.encode("utf-8"), hashlib.sha256).hexdigest()


def _verification_anchor(record: Mapping[str, Any]) -> str | None:
    """Return the claimed HMAC when the record presents a verification claim.

    Anchors are strictly shaped — only an ``hmac``/``signature`` value inside a
    ``verification`` or ``receipt`` mapping counts, so unrelated metadata (e.g.
    healing records carrying ``verification: {"verified": bool}``) is never
    mistaken for a signed claim. A mapping that carries such a value is a claim
    even when its other fields are missing; it must verify or be rejected.
    """
    verification = record.get("verification")
    if isinstance(verification, Mapping):
        claimed = verification.get("hmac")
        if isinstance(claimed, str) and claimed.strip():
            return claimed.strip()
    receipt = record.get("receipt")
    if isinstance(receipt, Mapping):
        signature = receipt.get("signature")
        claimed = signature if signature else receipt.get("hmac")
        if isinstance(claimed, str) and claimed.strip():
            return claimed.strip()
    return None


def is_eligible(
    record: Mapping[str, Any],
    all_records: Sequence[Mapping[str, Any]],
) -> tuple[bool, str]:
    """Return whether a record may become a training candidate and why not."""
    if record.get("source") != AGENT_TRAJECTORY_SOURCE:
        return False, REASON_NOT_TRAJECTORY

    # Integrity gate before identity/sibling rules: a record that presents a
    # verification/receipt claim must prove it cryptographically. Invalid,
    # forged, or unverifiable (no key) anchors fail closed — a fabricated
    # anchor must never self-certify an outcome.
    claimed_anchor = _verification_anchor(record)
    if claimed_anchor is not None:
        anchor_key = _verification_key()
        if anchor_key is None or not hmac.compare_digest(
            hmac_for_record(record, anchor_key), claimed_anchor
        ):
            return False, REASON_FORGED_VERIFICATION

    key = run_key(record)
    if not key:
        return False, REASON_NO_RUN_IDENTITY

    siblings = [
        sibling
        for sibling in all_records
        if sibling is not record and run_key(sibling) == key
    ]
    sibling_failed = any(
        sibling.get("outcome") != VERIFIED_OUTCOME for sibling in siblings
    )
    successful_trajectory_sibling = any(
        sibling.get("source") == AGENT_TRAJECTORY_SOURCE
        and sibling.get("outcome") == VERIFIED_OUTCOME
        for sibling in siblings
    )

    # A failed sibling invalidates the whole run. Classify an unsuccessful
    # record in a mixed run the same way, so every row for that run has the
    # stable run-level failure reason.
    if sibling_failed or (
        record.get("outcome") != VERIFIED_OUTCOME and successful_trajectory_sibling
    ):
        return False, REASON_RUN_HAS_FAILURE

    if record.get("outcome") != VERIFIED_OUTCOME:
        return False, REASON_NOT_VERIFIED

    return True, ""


def filter_eligible(
    records: Sequence[Mapping[str, Any]],
) -> tuple[list[Mapping[str, Any]], list[dict[str, Any]]]:
    """Partition records into eligible training rows and exclusion details."""
    kept: list[Mapping[str, Any]] = []
    excluded: list[dict[str, Any]] = []

    # Each record is evaluated against the complete input collection so the
    # sibling-failure rule cannot be weakened by incremental filtering.
    for record in records:
        eligible, reason = is_eligible(record, records)
        if eligible:
            kept.append(record)
        else:
            excluded.append(
                {"evidence_id": record.get("evidence_id"), "reason": reason}
            )

    return kept, excluded
