"""Dry-run and restore for the prompt_repairer quarantine store (RT-F1).

The prompt_repairer data-surface quarantine preserves artifacts under a
quarantine root — production ``data/_quarantine/`` — written by the documented
operator repair (see ``docs/PROMPTREPAIRER_STARTUP_RECOVERY_REMEDIATION.md``,
e.g. ``pending_transactions_quarantine.*.jsonl`` and
``prompt_repairer_journal.original.*.bak``). Until this module existed there
was NO dry-run or restore path, so quarantined artifacts could never be
returned.

Capabilities:

* ``list_quarantined(root)`` — dry-run listing of entries (id/kind/reason/size).
* ``restore_quarantined(root, entry_id)`` — restore ONE explicitly named entry.

Every operation is parameterized by the quarantine store root; there is no
default path, so rehearsal runs happen on temporary roots and the production
root (``data/_quarantine``) is only touched when an operator passes it
explicitly. Restore re-verifies the artifact against its manifest entry
(SHA-256 + byte count) and REFUSES on any mismatch (fail closed). Restore only
returns the artifact to its recorded original store path — it NEVER promotes,
never mutates candidate/lesson state, and never re-runs the promotion gate
(``promoted`` is always ``False`` in the result). The quarantine copy is
retained, so restore is reversible and idempotent.

Containment (RT-F1 round 6): the artifact must resolve INSIDE the quarantine
root and ``original_path`` must resolve INSIDE the enclosing store root
(``quarantine_root.parent``) outside the quarantine root itself. Drive-absolute
escapes, ``..`` traversal, and divergent targets are refused. A falsy or
absent ``sha256`` OR ``size_bytes`` is refused — never silently replaced by the
artifact's actual content/length.

Manifest schema (``QUARANTINE_MANIFEST.json`` in the root):

    {"entries": [{"id": str,            # unique entry id
                  "kind": str,          # artifact kind, e.g. "journal"/"pending_transactions"
                  "reason": str,        # why it was quarantined
                  "artifact": str,      # filename inside the quarantine root
                  "original_path": str, # absolute store path to restore to
                  "size_bytes": int,
                  "sha256": str,        # lowercase hex digest of the artifact
                  }]}

An operator-authored manifest is trusted as provenance input; the enforcement
boundary is the artifact re-hash performed against the manifest entry at
restore time. A root without a manifest can be dry-listed (entries are marked
``restorable: false``) but its artifacts can never be restored, because there
is no recorded digest to verify against — that is fail-closed, not a gap.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from pathlib import Path
from typing import Any

MANIFEST_NAME = "QUARANTINE_MANIFEST.json"


class QuarantineRestoreError(RuntimeError):
    """Restore was refused; nothing was written."""


def _load_manifest(root: Path) -> list[dict[str, Any]]:
    manifest_file = root / MANIFEST_NAME
    if not manifest_file.is_file():
        raise QuarantineRestoreError(
            f"no manifest at {manifest_file} - nothing can be restored without "
            "a recorded digest (fail closed)"
        )
    try:
        manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise QuarantineRestoreError(f"unreadable manifest {manifest_file}: {exc}") from exc
    entries = manifest.get("entries")
    if not isinstance(entries, list):
        raise QuarantineRestoreError(f"manifest {manifest_file} has no 'entries' list")
    return [e for e in entries if isinstance(e, dict)]


def _entry_report(
    entry: dict[str, Any], *, restorable: bool, size: int
) -> dict[str, Any]:
    return {
        "id": str(entry.get("id") or ""),
        "kind": str(entry.get("kind") or "artifact"),
        "reason": str(entry.get("reason") or ""),
        "size": size,
        "restorable": restorable,
    }


def list_quarantined(quarantine_root: str | Path) -> list[dict[str, Any]]:
    """Dry-run: list quarantined entries (id/kind/reason/size).

    Entries come from the manifest when one exists (``restorable: true`` only
    when the entry records BOTH a digest and a positive byte count — the same
    predicates restore enforces). A root without a manifest is listed from the
    directory contents so the operator can see what is quarantined; those
    entries are marked ``restorable: false`` because no digest is recorded.
    """
    root = Path(quarantine_root)
    entries: list[dict[str, Any]] = []
    manifest_file = root / MANIFEST_NAME
    if manifest_file.is_file():
        for entry in _load_manifest(root):
            size = 0
            try:
                size = int(entry.get("size_bytes") or 0)
            except (TypeError, ValueError):
                size = 0
            restorable = bool(
                str(entry.get("sha256") or "").strip()
                and isinstance(entry.get("size_bytes"), int)
                and entry["size_bytes"] > 0
            )
            entries.append(_entry_report(entry, restorable=restorable, size=size))
        return entries
    if root.is_dir():
        for path in sorted(root.iterdir()):
            if path.is_file() and path.name != MANIFEST_NAME:
                entries.append(
                    {
                        "id": path.name,
                        "kind": "artifact",
                        "reason": "unrecorded",
                        "size": path.stat().st_size,
                        "restorable": False,
                    }
                )
    return entries


def _require_within(target: Path, root: Path, what: str, entry_id: str) -> Path:
    """Resolve ``target`` and require it to resolve INSIDE ``root``.

    Rejects drive-absolute escapes, ``..`` traversal, and any path that does
    not resolve under the configured root (RT-F1 round 6): a tampered manifest
    must never make restore read from or write to an arbitrary absolute path.
    Returns the resolved target.
    """
    try:
        resolved_root = root.resolve(strict=False)
        resolved = target.expanduser().resolve(strict=False)
        resolved.relative_to(resolved_root)
    except (OSError, ValueError, RuntimeError) as exc:
        raise QuarantineRestoreError(
            f"entry {entry_id!r}: {what} {target!r} escapes the configured root "
            f"{root} - refusing"
        ) from exc
    return resolved


def restore_quarantined(
    quarantine_root: str | Path, entry_id: str
) -> dict[str, Any]:
    """Restore ONE explicitly named quarantined entry to its original store.

    Re-verifies the artifact against the manifest entry (SHA-256 + byte count)
    and raises ``QuarantineRestoreError`` on any mismatch or missing digest.
    Restore copies the artifact to ``original_path`` and NEVER promotes: the
    result always carries ``promoted: False``, and no candidate/lesson state is
    touched.

    Containment (RT-F1 round 6): the artifact must resolve INSIDE the
    quarantine root and ``original_path`` must resolve INSIDE the enclosing
    store root (``quarantine_root.parent``) but outside the quarantine root
    itself. Drive-absolute escapes, ``..`` traversal, and divergent targets
    are refused — a tampered manifest must never read or write an arbitrary
    absolute path. A falsy/absent ``size_bytes`` is refused (never silently
    replaced by the actual length).
    """
    root = Path(quarantine_root)
    entry = next(
        (e for e in _load_manifest(root) if str(e.get("id") or "") == entry_id),
        None,
    )
    if entry is None:
        raise QuarantineRestoreError(f"no quarantine entry with id {entry_id!r}")

    artifact_name = str(entry.get("artifact") or "").strip()
    if not artifact_name:
        raise QuarantineRestoreError(f"entry {entry_id!r} has no 'artifact'")
    # The artifact must resolve inside the quarantine root: reject absolute
    # artifact names and '..' traversal.
    artifact = _require_within(
        root / artifact_name, root, "artifact", entry_id
    )
    if not artifact.is_file():
        raise QuarantineRestoreError(
            f"artifact {artifact} for entry {entry_id!r} is missing"
        )

    # Re-verify content against the manifest entry BEFORE touching anything.
    # A tampered or falsy digest/size field must refuse (fail closed).
    artifact_bytes = artifact.read_bytes()
    actual_sha = hashlib.sha256(artifact_bytes).hexdigest()
    expected_sha = str(entry.get("sha256") or "").strip().lower()
    if not expected_sha:
        raise QuarantineRestoreError(
            f"entry {entry_id!r} has no recorded sha256 - refuse (fail closed)"
        )
    if not hmac.compare_digest(actual_sha, expected_sha):
        raise QuarantineRestoreError(
            f"entry {entry_id!r}: SHA-256 mismatch (artifact tampered or corrupt) "
            "- refusing restore"
        )
    raw_size = entry.get("size_bytes")
    if raw_size in (None, "") or not isinstance(raw_size, int) or raw_size <= 0:
        raise QuarantineRestoreError(
            f"entry {entry_id!r} has no recorded size_bytes - refuse (fail closed)"
        )
    expected_size = int(raw_size)
    if len(artifact_bytes) != expected_size:
        raise QuarantineRestoreError(
            f"entry {entry_id!r}: size mismatch "
            f"({len(artifact_bytes)} != {expected_size}) - refusing restore"
        )

    original = Path(str(entry.get("original_path") or "")).expanduser()
    if not original.is_absolute():
        raise QuarantineRestoreError(
            f"entry {entry_id!r}: original_path must be absolute, got {original!r}"
        )
    # The store root is the directory that encloses the quarantine root; the
    # restored file must land back inside it (never a drive-absolute escape).
    store_root = root.resolve().parent
    original = _require_within(original, store_root, "original_path", entry_id)
    try:
        original.relative_to(root)
    except ValueError:
        pass
    else:
        raise QuarantineRestoreError(
            f"entry {entry_id!r}: original_path {original} is inside the "
            "quarantine root - refusing"
        )

    print(
        f"[quarantine-restore] re-verified {artifact.name}: "
        f"sha256={actual_sha[:16]}… size={len(artifact_bytes)}"
    )
    if original.exists():
        if original.read_bytes() == artifact_bytes:
            return {
                "id": entry_id,
                "kind": str(entry.get("kind") or "artifact"),
                "restored_to": str(original),
                "bytes": len(artifact_bytes),
                "already_present": True,
                "promoted": False,
            }
        raise QuarantineRestoreError(
            f"entry {entry_id!r}: refusing to overwrite divergent file at {original}"
        )
    original.parent.mkdir(parents=True, exist_ok=True)
    # RT-F1 round 10 (TOCTOU): write the ALREADY-VERIFIED in-memory bytes
    # (sha256 + size checked above), never re-read the artifact path. A
    # quarantine artifact swapped after verification must not become the
    # restored content — the verified bytes are what lands at the target.
    original.write_bytes(artifact_bytes)
    print(
        f"[quarantine-restore] restored {entry_id!r} -> {original} "
        "(quarantine copy retained; NOT promoted)"
    )
    return {
        "id": entry_id,
        "kind": str(entry.get("kind") or "artifact"),
        "restored_to": str(original),
        "bytes": len(artifact_bytes),
        "already_present": False,
        "promoted": False,
    }