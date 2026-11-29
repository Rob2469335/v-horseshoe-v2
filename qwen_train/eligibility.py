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
``receipt`` claim is not trusted on the claim's word. Two producer shapes are
recognized and verified:

* **In-record anchors** — an ``hmac``/``signature`` value inside a
  ``verification`` or ``receipt`` mapping. The anchor must be a valid HMAC
  over the record's stable identity, claimed outcome, AND a canonical content
  digest of the record (``hmac_for_record``), keyed from the environment — so
  swapping identity, outcome, or any other record content after signing
  invalidates the anchor.
* **PromptRepairer producer shape** — an envelope (the record itself, its
  ``eval_result`` mapping, or its ``content`` mapping) carrying a ``receipt``
  dict WITHOUT an in-receipt signature plus a SIBLING ``receipt_sig``. The
  sibling signature is verified with the repairer's canonical-JSON HMAC
  scheme — ``json.dumps(receipt, sort_keys=True, separators=(",", ":"),
  ensure_ascii=False)`` — against the same environment key, so receipts
  minted by ``swarm_os/services/prompt_repairer.py::_sign_receipt`` verify
  unchanged. The receipt is additionally BOUND to the record that carries it:
  its identity fields (``evaluation_id``/``candidate_id``/``state_hash``/
  ``rule_hash``/… — see ``_RECEIPT_IDENTITY_FIELDS``) must map, matching
  case-insensitively, to fields on the record (top level or inside
  ``content``). A receipt with no mappable identity, or one whose identity
  disagrees with the record, rejects — so a genuine receipt pasted onto a
  forged record cannot validate.

An invalid, forged, or unverifiable anchor rejects the record
(``REASON_FORGED_VERIFICATION``) and a missing key fails closed. Records with
no anchor keep the legacy outcome rule exactly as before.
"""

from __future__ import annotations

import hashlib
import hmac
import json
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

# Identity fields a PromptRepairer receipt carries (mirrors the receipt
# construction in ``swarm_os/services/prompt_repairer.py``, lines 1541-1558:
# eval_id, candidate_id, hypothesis_id, state_hash, governance_version,
# evaluation_task_id, evaluation_id; ``rule_hash`` rides alongside it on the
# eval_result envelope). A receipt-kind claim binds to THE record that carries
# it through these fields (RT-H2 replay binding, round 10).
_RECEIPT_IDENTITY_FIELDS = (
    "evaluation_id",
    "evaluation_task_id",
    "candidate_id",
    "state_hash",
    "rule_hash",
    "governance_version",
    "hypothesis_id",
    "eval_id",
)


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


def _record_content_digest(record: Mapping[str, Any]) -> str:
    """SHA-256 of the record's canonical JSON, excluding the anchor fields.

    The claimed anchor (``verification``/``receipt``/``receipt_sig``) is never
    part of the digest: the anchor is attached AFTER signing, so including it
    would invalidate every honest signature. Everything else that identifies
    or describes the record is bound, so swapping identity, outcome, or any
    record content after signing invalidates the anchor.
    """
    clean = {
        key: value
        for key, value in record.items()
        if key not in ("verification", "receipt", "receipt_sig")
    }
    body = json.dumps(clean, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def _canonical_receipt_hmac(receipt: Mapping[str, Any], key: bytes) -> str:
    """Repairer canonical-JSON HMAC over a receipt dict (RT-H2 producer shape).

    Mirrors ``swarm_os/services/prompt_repairer.py::_sign_receipt``
    (lines 1299-1307): ``json.dumps(receipt, sort_keys=True,
    separators=(",", ":"), ensure_ascii=False)`` keyed with the same secret, so
    a receipt produced by the real producer (``eval_res["receipt"]`` +
    sibling ``eval_res["receipt_sig"]``) verifies unchanged.
    """
    body = json.dumps(
        receipt, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    return hmac.new(key, body.encode("utf-8"), hashlib.sha256).hexdigest()


def _record_identity_scope(record: Mapping[str, Any]) -> dict[str, Any]:
    """Flatten the record's mappable identity scope.

    Top-level fields plus the nested ``content`` mapping — the dataset adapter
    (``build_experience_dataset._as_gate_record``) promotes run identity out of
    ``content`` for production records, and a receipt identity field may live
    at either level. Returns a dict so lookups stay O(1).
    """
    scope = dict(record)
    content = record.get("content")
    if isinstance(content, Mapping):
        for key, value in content.items():
            scope.setdefault(key, value)
    return scope


def _receipt_binds_to_record(
    receipt: Mapping[str, Any], record: Mapping[str, Any]
) -> bool:
    """A receipt-kind claim is acceptable ONLY when the receipt's identity
    fields bind to THIS record (RT-H2 round 10 replay binding).

    Every identity field the receipt carries that ALSO exists on the record
    (top level or inside ``content``) must match, case-insensitively. At least
    one such mappable identity field must exist: a receipt with NO mappable
    identity cannot prove it belongs to this record and is rejected, so a
    genuine receipt pasted onto a forged record — or onto a record that does
    not carry the receipt's identity — never validates.
    """
    scope = _record_identity_scope(record)
    mappable = 0
    for field in _RECEIPT_IDENTITY_FIELDS:
        if field not in scope:
            continue
        mappable += 1
        record_value = str(scope.get(field) or "").strip().lower()
        receipt_value = str(receipt.get(field) or "").strip().lower()
        if not receipt_value or record_value != receipt_value:
            return False
    return mappable > 0


def hmac_for_record(record: Mapping[str, Any], key: bytes) -> str:
    """HMAC-SHA256 over identity, outcome, and a canonical content digest.

    Payload is ``<run_key>|<outcome>|<content_digest>`` where ``content_digest``
    is the SHA-256 of the record's canonical JSON minus its anchor fields. The
    signature therefore binds the outcome claim to the identity that carries it
    AND to the exact record content: replaying a signature onto another record,
    editing the outcome, or changing any record content after signing
    invalidates the anchor.
    """
    payload = (
        f"{run_key(record)}|{str(record.get('outcome') or '')}"
        f"|{_record_content_digest(record)}"
    )
    return hmac.new(key, payload.encode("utf-8"), hashlib.sha256).hexdigest()


def _sibling_receipt_claim(
    record: Mapping[str, Any],
) -> tuple[Mapping[str, Any], str] | None:
    """Return ``(receipt, receipt_sig)`` from the envelope carrying the receipt.

    The PromptRepairer producer writes ``eval_res["receipt"]`` (a dict with NO
    signature key) plus a SIBLING ``eval_res["receipt_sig"]``. Accept that
    shape on the record itself or on a nested envelope key (``eval_result``,
    ``content``, ``eval_res``) — the envelope is whichever mapping carries both
    a ``receipt`` dict and a sibling ``receipt_sig`` string. Returns None when
    no such claim exists.
    """
    candidates: list[Mapping[str, Any]] = [record]
    for key in ("eval_result", "content", "eval_res"):
        nested = record.get(key)
        if isinstance(nested, Mapping):
            candidates.append(nested)
    for envelope in candidates:
        receipt = envelope.get("receipt")
        sig = envelope.get("receipt_sig")
        if isinstance(receipt, Mapping) and isinstance(sig, str) and sig.strip():
            return receipt, sig.strip()
    return None


def _verification_anchor(
    record: Mapping[str, Any],
) -> tuple[str, str, Mapping[str, Any] | None] | None:
    """Return ``(kind, claimed, payload)`` when the record presents a claim.

    * ``("record", claimed, None)`` — an ``hmac``/``signature`` value inside a
      ``verification`` or ``receipt`` mapping; ``claimed`` verifies against
      ``hmac_for_record`` over this record.
    * ``("receipt", claimed, receipt_dict)`` — the sibling ``receipt_sig`` on
      the envelope carrying the receipt; ``claimed`` verifies against the
      repairer canonical-JSON HMAC over ``receipt_dict``.

    Anchors are strictly shaped, so unrelated metadata (e.g. healing records
    carrying ``verification: {"verified": bool}``) is never mistaken for a
    signed claim. A mapping that carries a claim is a claim even when its other
    fields are missing; it must verify or be rejected.
    """
    verification = record.get("verification")
    if isinstance(verification, Mapping):
        claimed = verification.get("hmac")
        if isinstance(claimed, str) and claimed.strip():
            return ("record", claimed.strip(), None)
    receipt = record.get("receipt")
    if isinstance(receipt, Mapping):
        signature = receipt.get("signature")
        claimed = signature if signature else receipt.get("hmac")
        if isinstance(claimed, str) and claimed.strip():
            return ("record", claimed.strip(), None)
    sibling = _sibling_receipt_claim(record)
    if sibling is not None:
        receipt_dict, sig = sibling
        return ("receipt", sig, receipt_dict)
    return None


def _verify_claimed_anchor(record: Mapping[str, Any]) -> bool:
    """Verify any presented anchor claim against the trusted key.

    Returns True when the record presents NO claim, or a claim that verifies
    with the exact scheme that produced it. Returns False (fail closed) when a
    claim is present but unverifiable — no key, wrong scheme, or a mismatch.
    """
    anchor = _verification_anchor(record)
    if anchor is None:
        return True
    kind, claimed, payload = anchor
    anchor_key = _verification_key()
    if anchor_key is None:
        return False
    if kind == "record":
        expected = hmac_for_record(record, anchor_key)
    else:
        # RT-H2 round 10 (replay binding): a receipt-kind claim is acceptable
        # ONLY when the receipt's identity fields bind to THIS record. With no
        # mappable identity, or on any mismatch, fail closed — a genuine receipt
        # pasted onto a forged record must never validate.
        if not _receipt_binds_to_record(payload, record):
            return False
        expected = _canonical_receipt_hmac(payload, anchor_key)
    try:
        return hmac.compare_digest(expected, claimed)
    except Exception:
        return False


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
    if not _verify_claimed_anchor(record):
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
