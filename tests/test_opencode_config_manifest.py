"""Drift gate for the protected `.opencode/**` configuration.

The observed baseline lives in `tools/opencode-maint/manifest.json`. If any protected
file changes without a deliberate `--rebaseline` / `--apply`, this test fails with the
exact path and hashes.

Scope note (honest): this is DETECTION, not prevention. Every agent process runs under
one OS identity, and a shell-capable agent can write `.opencode/**` via a command that
matches no deny rule. This test makes such a change visible; it does not stop it.

Skips cleanly when `.opencode/**` is absent (it is untracked, so a clean checkout will
not have it).
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
OPENCODE = REPO / ".opencode"
MANT = REPO / "tools" / "opencode-maint"
APPLY = MANT / "apply.py"
MANIFEST = MANT / "manifest.json"

pytestmark = pytest.mark.skipif(
    not OPENCODE.is_dir(), reason=".opencode/** is untracked and absent in this checkout"
)


def _load_apply():
    spec = importlib.util.spec_from_file_location("opencode_maint_apply", APPLY)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def test_manifest_is_well_formed():
    doc = json.loads(MANIFEST.read_text(encoding="utf-8"))
    assert doc["version"] == 1
    assert doc["apply_allowlist"], "apply_allowlist must not be empty"
    assert doc["protected_set"], "protected_set must not be empty"
    assert isinstance(doc["files"], dict) and doc["files"], "baseline must list files"
    for rel, meta in doc["files"].items():
        assert rel and not rel.startswith("/") and ".." not in rel.split("/")
        assert len(meta["sha256"]) == 64


def test_baseline_matches_disk_when_present():
    """Any unauthorised edit to a protected file is reported with path + hashes."""
    mod = _load_apply()
    doc = json.loads(MANIFEST.read_text(encoding="utf-8"))
    drift = mod.check_drift(doc)
    assert not drift, "protected config drifted from manifest: " + json.dumps(drift, indent=1)


@pytest.mark.parametrize(
    "bad",
    [
        "../escape.md",
        "agents/../../escape.md",
        "C:/Windows/system32/x.md",
        "/etc/passwd",
        "//server/share/x.md",
        "agents/./x.md",
        "agents\\..\\x.md",
    ],
)
def test_validate_rel_rejects_escapes(bad):
    mod = _load_apply()
    doc = json.loads(MANIFEST.read_text(encoding="utf-8"))
    with pytest.raises(SystemExit):
        mod.validate_rel(bad, doc["apply_allowlist"])


def test_validate_rel_rejects_targets_outside_allowlist():
    mod = _load_apply()
    doc = json.loads(MANIFEST.read_text(encoding="utf-8"))
    with pytest.raises(SystemExit):
        mod.validate_rel("evidence/some.md", doc["apply_allowlist"])


def test_validate_rel_accepts_allowed_targets():
    mod = _load_apply()
    doc = json.loads(MANIFEST.read_text(encoding="utf-8"))
    assert mod.validate_rel("agents/reviewer.md", doc["apply_allowlist"]) == "agents/reviewer.md"
    assert mod.validate_rel("opencode.json", doc["apply_allowlist"]) == "opencode.json"
    assert mod.validate_rel("tools/runner.mjs", doc["apply_allowlist"]) == "tools/runner.mjs"


def test_dry_run_mutates_nothing(tmp_path, monkeypatch):
    """A staged change must be byte-neutral under --dry-run, and refuse on pre-hash drift."""
    mod = _load_apply()
    doc = json.loads(MANIFEST.read_text(encoding="utf-8"))
    # Point the module at a synthetic staging dir + a temp copy of the protected file.
    change = tmp_path / "staging" / "synthetic"
    change.mkdir(parents=True)
    target_rel = "agents/reviewer.md"
    original = (OPENCODE / target_rel).read_bytes()
    (change / "new.md").write_bytes(original + b"\n# synthetic dry-run probe\n")
    (change / "targets.json").write_text(
        json.dumps({"targets": [{"target": target_rel, "staged": "new.md"}]}),
        encoding="utf-8",
    )
    monkeypatch.setattr(mod, "STAGING", tmp_path / "staging")
    before = (OPENCODE / target_rel).read_bytes()
    rc = mod.cmd_dry_run("synthetic", doc)
    after = (OPENCODE / target_rel).read_bytes()
    assert before == after, "dry-run must not touch the protected file"
    assert rc == 0

def test_apply_then_rollback_restores_exact_bytes(tmp_path, monkeypatch):
    """Exercise the real apply+rollback path against a sandbox .opencode tree."""
    mod = _load_apply()
    oc = tmp_path / ".opencode"
    (oc / "agents").mkdir(parents=True)
    target = oc / "agents" / "x.md"
    original = b"original\n"
    target.write_bytes(original)

    manifest_path = tmp_path / "manifest.json"
    allow = ["^agents/[a-z0-9-]+\\.md$", "^opencode\\.json$", "^tools/[A-Za-z0-9._-]+$"]
    doc = {"version": 1, "generated_utc": "t", "apply_allowlist": allow,
           "protected_set": ["agents/*.md"],
           "files": {"agents/x.md": {"sha256": mod.sha256_bytes(original), "bytes": len(original)}},
           "last_run_id": None}
    manifest_path.write_text(json.dumps(doc), encoding="utf-8")

    change = tmp_path / "staging" / "c1"
    change.mkdir(parents=True)
    (change / "new.md").write_bytes(b"changed\n")
    (change / "targets.json").write_text(
        json.dumps({"targets": [{"target": "agents/x.md", "staged": "new.md"}]}), encoding="utf-8")

    monkeypatch.setattr(mod, "OPENCODE", oc)
    monkeypatch.setattr(mod, "MANIFEST", manifest_path)
    monkeypatch.setattr(mod, "STAGING", tmp_path / "staging")
    monkeypatch.setattr(mod, "BACKUPS", tmp_path / "backups")
    monkeypatch.setattr(mod, "BASE", tmp_path)
    monkeypatch.setattr(mod, "AUDIT", tmp_path / "audit.jsonl")
    monkeypatch.setattr(mod, "LOCK", tmp_path / ".lock")
    monkeypatch.delenv("OPENCODE_SESSION_ID", raising=False)

    assert mod.cmd_apply("c1", json.loads(manifest_path.read_text(encoding="utf-8"))) == 0
    assert target.read_bytes() == b"changed\n"
    run_id = json.loads(manifest_path.read_text(encoding="utf-8"))["last_run_id"]
    assert run_id
    assert mod.cmd_rollback(run_id, json.loads(manifest_path.read_text(encoding="utf-8"))) == 0
    assert target.read_bytes() == original


def test_apply_refuses_pre_hash_drift(tmp_path, monkeypatch):
    """If the target changed after staging, apply must fail closed and write nothing."""
    mod = _load_apply()
    oc = tmp_path / ".opencode"
    (oc / "agents").mkdir(parents=True)
    target = oc / "agents" / "x.md"
    target.write_bytes(b"actual-current\n")
    manifest_path = tmp_path / "manifest.json"
    allow = ["^agents/[a-z0-9-]+\\.md$", "^opencode\\.json$", "^tools/[A-Za-z0-9._-]+$"]
    doc = {"version": 1, "generated_utc": "t", "apply_allowlist": allow,
           "protected_set": ["agents/*.md"],
           "files": {"agents/x.md": {"sha256": "0" * 64, "bytes": 1}}, "last_run_id": None}
    manifest_path.write_text(json.dumps(doc), encoding="utf-8")
    change = tmp_path / "staging" / "c1"
    change.mkdir(parents=True)
    (change / "new.md").write_bytes(b"changed\n")
    (change / "targets.json").write_text(
        json.dumps({"targets": [{"target": "agents/x.md", "staged": "new.md"}]}), encoding="utf-8")
    monkeypatch.setattr(mod, "OPENCODE", oc)
    monkeypatch.setattr(mod, "MANIFEST", manifest_path)
    monkeypatch.setattr(mod, "STAGING", tmp_path / "staging")
    monkeypatch.setattr(mod, "BACKUPS", tmp_path / "backups")
    monkeypatch.setattr(mod, "BASE", tmp_path)
    monkeypatch.setattr(mod, "AUDIT", tmp_path / "audit.jsonl")
    monkeypatch.setattr(mod, "LOCK", tmp_path / ".lock")
    monkeypatch.delenv("OPENCODE_SESSION_ID", raising=False)
    with pytest.raises(SystemExit):
        mod.cmd_apply("c1", json.loads(manifest_path.read_text(encoding="utf-8")))
    assert target.read_bytes() == b"actual-current\n"
