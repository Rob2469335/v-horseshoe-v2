"""RT-F1: quarantine restore for the prompt_repairer store.

Rehearsal-only suite: every quarantine root is a per-test tmp store; the
production ``data/_quarantine`` root is never passed to the module. A separate
test hashes the production quarantine files unmodified before and after a full
rehearsal round to prove the capability never touches them.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import pytest

from swarm_os.services.quarantine_restore import (
    MANIFEST_NAME,
    QuarantineRestoreError,
    list_quarantined,
    restore_quarantined,
)

PRODUCTION_QUARANTINE = (
    Path(__file__).resolve().parent.parent / "data" / "_quarantine"
)


def _write_quarantined_entry(
    root: Path,
    store: Path,
    *,
    entry_id: str,
    kind: str = "pending_transactions",
    reason: str = "test quarantine",
    artifact_name: str | None = None,
    content: bytes = b'{"phase": "qdrant_applied", "candidate_id": "cand_fake"}\n',
) -> dict:
    """Write one artifact + a manifest recording it, return the manifest entry."""
    artifact_name = artifact_name or f"{entry_id}.jsonl"
    artifact = root / artifact_name
    artifact.write_bytes(content)
    original = store / f"{entry_id}.jsonl"
    entry = {
        "id": entry_id,
        "kind": kind,
        "reason": reason,
        "artifact": artifact_name,
        "original_path": str(original),
        "size_bytes": len(content),
        "sha256": hashlib.sha256(content).hexdigest(),
    }
    return entry


def _write_manifest(root: Path, entries: list[dict]) -> None:
    (root / MANIFEST_NAME).write_text(
        json.dumps({"entries": entries}), encoding="utf-8"
    )


def _production_quarantine_hashes() -> dict[str, str]:
    return {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(PRODUCTION_QUARANTINE.iterdir())
        if p.is_file()
    }


def test_dry_run_lists_quarantined_entries(tmp_path: Path) -> None:
    root = tmp_path / "qstore"
    store = tmp_path / "store"
    root.mkdir()
    entry = _write_quarantined_entry(root, store, entry_id="entry-a")
    _write_manifest(root, [entry])

    listed = list_quarantined(root)

    assert len(listed) == 1
    item = listed[0]
    assert item["id"] == "entry-a"
    assert item["kind"] == "pending_transactions"
    assert item["reason"] == "test quarantine"
    assert item["size"] == entry["size_bytes"]
    assert item["restorable"] is True


def test_dry_run_lists_manifestless_root_as_unrestorable(tmp_path: Path) -> None:
    root = tmp_path / "qstore"
    root.mkdir()
    (root / "pending_transactions_quarantine.20261002T225914Z.jsonl").write_text(
        "{}", encoding="utf-8"
    )

    listed = list_quarantined(root)

    assert len(listed) == 1
    assert listed[0]["restorable"] is False
    assert listed[0]["reason"] == "unrecorded"
    assert listed[0]["kind"] == "artifact"


def test_restore_refuses_corrupt_hash_mismatched_artifact(tmp_path: Path) -> None:
    root = tmp_path / "qstore"
    store = tmp_path / "store"
    root.mkdir()
    entry = _write_quarantined_entry(root, store, entry_id="entry-corrupt")
    _write_manifest(root, [entry])
    # Tamper the artifact after the manifest digest was recorded.
    (root / entry["artifact"]).write_bytes(b"tampered-content")

    with pytest.raises(QuarantineRestoreError, match=re.escape("SHA-256 mismatch")):
        restore_quarantined(root, "entry-corrupt")

    assert not (store / "entry-corrupt.jsonl").exists()
    # The quarantine artifact itself is left untouched.
    assert (root / entry["artifact"]).read_bytes() == b"tampered-content"


def test_restore_refuses_entry_without_recorded_digest(tmp_path: Path) -> None:
    root = tmp_path / "qstore"
    store = tmp_path / "store"
    root.mkdir()
    entry = _write_quarantined_entry(root, store, entry_id="entry-nodigest")
    del entry["sha256"]
    entry["size_bytes"] = 0
    _write_manifest(root, [entry])

    with pytest.raises(QuarantineRestoreError, match=re.escape("no recorded sha256")):
        restore_quarantined(root, "entry-nodigest")
    assert not (store / "entry-nodigest.jsonl").exists()


def test_restore_returns_valid_artifact_to_correct_store(tmp_path: Path) -> None:
    root = tmp_path / "qstore"
    store = tmp_path / "store"
    root.mkdir()
    content = b'{"phase": "committed", "candidate_id": "cand_2"}\n'
    entry = _write_quarantined_entry(
        root, store, entry_id="entry-valid", content=content
    )
    _write_manifest(root, [entry])

    result = restore_quarantined(root, "entry-valid")

    restored = store / "entry-valid.jsonl"
    assert restored.read_bytes() == content
    assert result["id"] == "entry-valid"
    assert result["restored_to"] == str(restored)
    assert result["bytes"] == len(content)
    assert result["promoted"] is False
    # Quarantine copy is retained; restore stays reversible/idempotent.
    assert (root / entry["artifact"]).read_bytes() == content


def test_restore_is_idempotent_when_already_present_identical(tmp_path: Path) -> None:
    root = tmp_path / "qstore"
    store = tmp_path / "store"
    root.mkdir()
    content = b'{"phase": "committed", "candidate_id": "cand_4"}\n'
    entry = _write_quarantined_entry(
        root, store, entry_id="entry-again", content=content
    )
    _write_manifest(root, [entry])
    store.mkdir()
    (store / "entry-again.jsonl").write_bytes(content)

    result = restore_quarantined(root, "entry-again")

    assert result["already_present"] is True
    assert result["promoted"] is False
    assert (store / "entry-again.jsonl").read_bytes() == content


def test_restore_refuses_divergent_existing_target(tmp_path: Path) -> None:
    root = tmp_path / "qstore"
    store = tmp_path / "store"
    root.mkdir()
    content = b'{"phase": "committed", "candidate_id": "cand_5"}\n'
    entry = _write_quarantined_entry(
        root, store, entry_id="entry-clobber", content=content
    )
    _write_manifest(root, [entry])
    store.mkdir()
    (store / "entry-clobber.jsonl").write_bytes(b"divergent")

    with pytest.raises(QuarantineRestoreError, match=re.escape("refusing to overwrite")):
        restore_quarantined(root, "entry-clobber")
    assert (store / "entry-clobber.jsonl").read_bytes() == b"divergent"


def test_restore_unknown_entry_is_refused(tmp_path: Path) -> None:
    root = tmp_path / "qstore"
    store = tmp_path / "store"
    root.mkdir()
    entry = _write_quarantined_entry(root, store, entry_id="entry-only")
    _write_manifest(root, [entry])

    with pytest.raises(QuarantineRestoreError, match=re.escape("no quarantine entry")):
        restore_quarantined(root, "no-such-entry")


def test_restore_never_promotes_and_touches_only_the_artifact(tmp_path: Path) -> None:
    root = tmp_path / "qstore"
    store = tmp_path / "store"
    root.mkdir()
    entry = _write_quarantined_entry(
        root, store, entry_id="entry-nopromote", content=b"payload\n"
    )
    _write_manifest(root, [entry])

    result = restore_quarantined(root, "entry-nopromote")

    assert result["promoted"] is False
    # The result dict has no promotion/state fields at all.
    assert "candidate_state" not in result
    assert "lesson_id" not in result
    # The store directory contains exactly the restored artifact: no
    # candidates/journal/audit files were written by the restore path.
    assert sorted(p.name for p in store.iterdir()) == ["entry-nopromote.jsonl"]


def test_production_quarantine_frame_untouched_by_rehearsal(tmp_path: Path) -> None:
    """Full rehearsal round on tmp stores; production data/_quarantine unchanged.

    Only read-only hashing touches the production root: the module under test
    is never handed that path and writes nothing there.
    """
    if not PRODUCTION_QUARANTINE.is_dir():
        pytest.skip("production data/_quarantine not present in this checkout")

    before = _production_quarantine_hashes()
    assert before, "production quarantine dir unexpectedly empty"

    root = tmp_path / "qstore"
    store = tmp_path / "store"
    root.mkdir()
    content = b'{"phase": "committed", "candidate_id": "cand_9"}\n'
    entry = _write_quarantined_entry(
        root, store, entry_id="entry-rehearsal", content=content
    )
    _write_manifest(root, [entry])
    assert list_quarantined(root)[0]["id"] == "entry-rehearsal"
    assert restore_quarantined(root, "entry-rehearsal")["promoted"] is False
    corrupt = _write_quarantined_entry(
        root, store, entry_id="entry-rehearsal-corrupt", content=content
    )
    _write_manifest(root, [entry, corrupt])
    (root / corrupt["artifact"]).write_bytes(b"x")

    with pytest.raises(QuarantineRestoreError):
        restore_quarantined(root, "entry-rehearsal-corrupt")

    assert _production_quarantine_hashes() == before


# --- RT-F1 (round 6): containment + falsy-size refusal ---------------------


def test_restore_refuses_traversal_artifact_name(tmp_path: Path) -> None:
    """A manifest artifact name with '..' or an absolute path escapes the
    quarantine root and must be refused — never read from outside."""
    root = tmp_path / "qstore"
    store = tmp_path / "store"
    root.mkdir()
    outside = tmp_path / "outside.jsonl"
    outside.write_bytes(b"secret")
    entry = _write_quarantined_entry(
        root, store, entry_id="entry-trav", artifact_name="..\\outside.jsonl"
    )
    entry["sha256"] = hashlib.sha256(b"secret").hexdigest()
    entry["size_bytes"] = len(b"secret")
    _write_manifest(root, [entry])

    with pytest.raises(QuarantineRestoreError, match=re.escape("escapes the configured root")):
        restore_quarantined(root, "entry-trav")

    # Try an absolute artifact name too.
    entry2 = _write_quarantined_entry(
        root, store, entry_id="entry-abs", artifact_name=str(outside)
    )
    entry2["sha256"] = hashlib.sha256(b"secret").hexdigest()
    entry2["size_bytes"] = len(b"secret")
    _write_manifest(root, [entry, entry2])
    with pytest.raises(QuarantineRestoreError, match=re.escape("escapes the configured root")):
        restore_quarantined(root, "entry-abs")


def test_restore_refuses_original_path_outside_store_root(tmp_path: Path) -> None:
    """original_path that resolves OUTSIDE the store root (quarantine root's
    parent) must be refused — a tampered manifest cannot restore elsewhere."""
    root = tmp_path / "qstore"
    store = tmp_path / "store"
    root.mkdir()
    content = b'{"phase": "committed", "candidate_id": "cand_x"}\n'
    entry = _write_quarantined_entry(
        root, store, entry_id="entry-escape", content=content
    )
    entry["sha256"] = hashlib.sha256(content).hexdigest()
    entry["size_bytes"] = len(content)
    # Target a sibling outside the store root (root.parent is tmp_path).
    entry["original_path"] = str(tmp_path.parent / "escape.jsonl")
    _write_manifest(root, [entry])

    with pytest.raises(QuarantineRestoreError, match=re.escape("escapes the configured root")):
        restore_quarantined(root, "entry-escape")


def test_restore_refuses_divergent_original_path_traversal(tmp_path: Path) -> None:
    """original_path with '..' traversal that lands outside the store root must
    be refused by the resolved-path containment check."""
    root = tmp_path / "qstore"
    store = tmp_path / "store"
    root.mkdir()
    content = b'{"phase": "committed", "candidate_id": "cand_y"}\n'
    entry = _write_quarantined_entry(
        root, store, entry_id="entry-div", content=content
    )
    entry["sha256"] = hashlib.sha256(content).hexdigest()
    entry["size_bytes"] = len(content)
    entry["original_path"] = str(tmp_path / "qstore" / ".." / ".." / "escape.jsonl")
    _write_manifest(root, [entry])

    with pytest.raises(QuarantineRestoreError, match=re.escape("escapes the configured root")):
        restore_quarantined(root, "entry-div")


def test_restore_refuses_falsy_size_bytes(tmp_path: Path) -> None:
    """A falsy or absent size_bytes must be refused — the code must NOT fall
    back to the artifact's actual length (documented contract)."""
    root = tmp_path / "qstore"
    store = tmp_path / "store"
    root.mkdir()
    content = b'{"phase": "committed", "candidate_id": "cand_z"}\n'
    entry = _write_quarantined_entry(
        root, store, entry_id="entry-size0", content=content
    )
    entry["sha256"] = hashlib.sha256(content).hexdigest()
    entry["size_bytes"] = 0
    _write_manifest(root, [entry])
    with pytest.raises(QuarantineRestoreError, match=re.escape("no recorded size_bytes")):
        restore_quarantined(root, "entry-size0")

    entry_missing = _write_quarantined_entry(
        root, store, entry_id="entry-size-missing", content=content
    )
    entry_missing["sha256"] = hashlib.sha256(content).hexdigest()
    del entry_missing["size_bytes"]
    _write_manifest(root, [entry_missing])
    with pytest.raises(QuarantineRestoreError, match=re.escape("no recorded size_bytes")):
        restore_quarantined(root, "entry-size-missing")


def test_restore_refuses_tampered_manifest_digest_fields(tmp_path: Path) -> None:
    """Manifest tampering on the digest fields (sha256 / size_bytes) must refuse:
    a changed sha256 that no longer matches the artifact, and a wrong size."""
    root = tmp_path / "qstore"
    store = tmp_path / "store"
    root.mkdir()
    entry = _write_quarantined_entry(root, store, entry_id="entry-tamper")
    _write_manifest(root, [entry])
    # Tamper the recorded digest field only (artifact itself untouched).
    tampered = dict(entry)
    tampered["sha256"] = "0" * 64
    _write_manifest(root, [tampered])
    with pytest.raises(QuarantineRestoreError, match=re.escape("SHA-256 mismatch")):
        restore_quarantined(root, "entry-tamper")

    tampered2 = dict(entry)
    tampered2["size_bytes"] = tampered2["size_bytes"] + 1
    _write_manifest(root, [tampered2])
    with pytest.raises(QuarantineRestoreError, match=re.escape("size mismatch")):
        restore_quarantined(root, "entry-tamper")


def test_restore_writes_verified_bytes_not_a_swapped_artifact(tmp_path: Path, monkeypatch) -> None:
    """RT-F1 round 10 (TOCTOU): restore must write the in-memory VERIFIED bytes.

    The old code re-read the artifact path via ``shutil.copy2`` AFTER hashing
    the in-memory bytes, so an artifact swapped between verification and copy
    landed at the target. The harness swaps the artifact inside the copy seam
    (module-global ``shutil`` in the pre-fix code); the fixed code never calls
    copy2 and restores the verified bytes.
    """
    import shutil

    root = tmp_path / "qstore"
    store = tmp_path / "store"
    root.mkdir()
    content = b'{"phase": "committed", "candidate_id": "cand_toctou"}\n'
    entry = _write_quarantined_entry(
        root, store, entry_id="entry-toctou", content=content
    )
    _write_manifest(root, [entry])

    real_copy2 = shutil.copy2

    def _swap_then_copy2(src, dst, *args, **kwargs):
        # simulate the TOCTOU window: after verification, the quarantine
        # artifact is replaced with different bytes before the copy happens
        Path(src).write_bytes(b"evil-swapped-after-verification")
        return real_copy2(src, dst, *args, **kwargs)

    monkeypatch.setattr(shutil, "copy2", _swap_then_copy2)

    result = restore_quarantined(root, "entry-toctou")

    restored = store / "entry-toctou.jsonl"
    # what lands at the target is the VERIFIED in-memory bytes, not the swap
    assert restored.read_bytes() == content
    assert result["bytes"] == len(content)
    # revert-then-pass: under the pre-fix code the swap seam fired and the
    # restored file carried the evil bytes; the fixed code never re-reads the
    # path, so the swap seam stays silent and the verified bytes land.
    assert (root / entry["artifact"]).read_bytes() == content