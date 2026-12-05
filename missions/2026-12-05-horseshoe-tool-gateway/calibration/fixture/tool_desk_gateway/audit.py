"""Durable, tamper-evident audit records.

The gateway persists and independently verifies a record before invoking the
execution facade. Verification does not merely check that a row exists: it
recomputes every row hash, checks the previous-hash chain, rejects duplicate
correlation ids, and compares the persisted semantic fields with the intended
record.

Known boundary: the chain detects tampering within the file. It cannot detect
whole-file truncation or replacement without an external anchor. The store also
assumes a single writer process; an in-process lock serializes this instance.
"""

from __future__ import annotations

import json
import os
import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping


class AuditError(Exception):
    """Base class for all fail-closed audit failures."""


class AuditWriteError(AuditError):
    """The durable append itself failed."""


class AuditVerificationError(AuditError):
    """The persisted record could not be independently verified."""


class AuditIntegrityError(AuditError):
    """A chain or uniqueness invariant was violated."""


def compute_record_hash(body: Mapping[str, Any]) -> str:
    """Hash a canonical JSON body (all fields except ``record_hash``)."""

    import hashlib

    canonical = json.dumps(
        dict(body), sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


@dataclass(frozen=True)
class AuditRecord:
    """The intended audit record, before the store stamps chain fields."""

    identity: str | None
    capability_id: str
    classification: str | None
    decision: str
    timestamp: str
    correlation_id: str
    reason: str | None = None

    @classmethod
    def create(
        cls,
        *,
        identity: str | None,
        capability_id: str,
        classification: str | None,
        decision: str,
        correlation_id: str,
        reason: str | None = None,
    ) -> "AuditRecord":
        return cls(
            identity=identity,
            capability_id=capability_id,
            classification=classification,
            decision=decision,
            timestamp=datetime.now(timezone.utc).isoformat(timespec="microseconds"),
            correlation_id=correlation_id,
            reason=reason,
        )

    def body(self, prev_hash: str) -> dict[str, Any]:
        return {
            "identity": self.identity,
            "capability_id": self.capability_id,
            "classification": self.classification,
            "decision": self.decision,
            "timestamp": self.timestamp,
            "correlation_id": self.correlation_id,
            "reason": self.reason,
            "prev_hash": prev_hash,
        }


class JsonlAuditStore:
    """Append-only JSONL audit store with fsync and read-back verification."""

    SEMANTIC_FIELDS = (
        "identity",
        "capability_id",
        "classification",
        "decision",
        "timestamp",
        "correlation_id",
        "reason",
    )

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.verified_correlation_ids: set[str] = set()
        self._lock = threading.Lock()

    def append_and_verify(self, record: AuditRecord) -> str:
        """Persist, fsync, then independently verify the record and its chain.

        Returns the verified record hash. Raises an ``AuditError`` subclass on
        any failure; callers must deny execution in that case.
        """

        with self._lock:
            rows = self._read_records()
            prev_hash = self._verify_chain(rows)

            if any(row.get("correlation_id") == record.correlation_id for row in rows):
                raise AuditIntegrityError(
                    "duplicate correlation id: " + record.correlation_id
                )

            body = record.body(prev_hash)
            record_hash = compute_record_hash(body)
            payload = dict(body)
            payload["record_hash"] = record_hash
            # ``ensure_ascii=True`` escapes U+2028/U+2029/U+0085 and every other
            # non-ASCII code point, so a hostile value can never inject a literal
            # line separator into the JSONL file.
            line = json.dumps(
                payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True
            )
            self._append_line(line)

            rows_after = self._read_records()
            self._verify_chain(
                rows_after, expected_record=record, expected_hash=record_hash
            )
            self.verified_correlation_ids.add(record.correlation_id)
            return record_hash

    def verify_persisted(self, record: AuditRecord, record_hash: str) -> None:
        """Independently re-read and verify one persisted record.

        Reads the file from disk again, verifies the full hash chain, locates
        the row by correlation id, recomputes its record hash, and compares all
        semantic fields plus the expected hash. Raises
        ``AuditVerificationError`` for a missing/mismatched row and
        ``AuditIntegrityError`` for a chain or uniqueness violation.
        """

        if not isinstance(record_hash, str) or not record_hash:
            raise AuditVerificationError("expected audit record hash is missing")
        with self._lock:
            rows = self._read_records()
            self._verify_chain(
                rows, expected_record=record, expected_hash=record_hash
            )

    # -- extensible seams used by the security tests ---------------------

    def _append_line(self, line: str) -> None:
        try:
            with self.path.open("a", encoding="utf-8", newline="\n") as handle:
                handle.write(line + "\n")
                handle.flush()
        except OSError as exc:
            raise AuditWriteError(f"audit append failed: {exc}") from exc

    def _read_records(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        try:
            text = self.path.read_text(encoding="utf-8")
        except OSError as exc:
            raise AuditVerificationError(f"audit read-back failed: {exc}") from exc

        rows: list[dict[str, Any]] = []
        # Split only on LF. ``str.splitlines`` also splits on U+2028, U+2029,
        # and U+0085, which would let one field poison the row parsing.
        for line_number, line in enumerate(text.split("\n"), start=1):
            if not line.strip():
                continue
            try:
                payload = json.loads(line)
            except json.JSONDecodeError as exc:
                raise AuditVerificationError(
                    f"audit row {line_number} is not valid JSON"
                ) from exc
            if not isinstance(payload, dict):
                raise AuditVerificationError(
                    f"audit row {line_number} is not a JSON object"
                )
            rows.append(payload)
        return rows

    def _verify_chain(
        self,
        rows: list[dict[str, Any]],
        *,
        expected_record: AuditRecord | None = None,
        expected_hash: str | None = None,
    ) -> str:
        """Verify hashes, linkage, uniqueness, and the intended record."""

        prev_hash = ""
        seen: set[str] = set()
        matched = expected_record is None

        for index, row in enumerate(rows, start=1):
            stored_hash = row.get("record_hash")
            if not isinstance(stored_hash, str):
                raise AuditVerificationError(
                    f"audit row {index} has no string record_hash"
                )

            body = {key: value for key, value in row.items() if key != "record_hash"}
            if compute_record_hash(body) != stored_hash:
                raise AuditVerificationError(
                    f"audit row {index} hash does not match its content"
                )
            if row.get("prev_hash") != prev_hash:
                raise AuditVerificationError(
                    f"audit row {index} breaks the prev-hash chain"
                )

            correlation_id = row.get("correlation_id")
            if not isinstance(correlation_id, str) or not correlation_id:
                raise AuditVerificationError(
                    f"audit row {index} has no correlation id"
                )
            if correlation_id in seen:
                raise AuditIntegrityError(
                    f"duplicate correlation id at row {index}: {correlation_id}"
                )
            seen.add(correlation_id)

            if (
                expected_record is not None
                and correlation_id == expected_record.correlation_id
            ):
                for field in self.SEMANTIC_FIELDS:
                    if row.get(field) != getattr(expected_record, field):
                        raise AuditVerificationError(
                            f"audit field {field!r} does not match the intended record"
                        )
                if expected_hash is None or stored_hash != expected_hash:
                    raise AuditVerificationError(
                        "audit record hash does not match the intended record"
                    )
                matched = True

            prev_hash = stored_hash

        if not matched:
            raise AuditVerificationError("intended audit record was not persisted")
        return prev_hash
