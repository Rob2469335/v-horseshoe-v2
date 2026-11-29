#!/usr/bin/env python3
"""Owner-run maintenance patcher for the protected `.opencode/**` tree.

WHY THIS EXISTS
---------------
Every agent identity capable of writing is denied `edit` on `.opencode/**`, and the
read-only roles cannot write at all. That deny is deliberate: an agent must never be
able to rewrite its own security boundary. But the owner must still be able to change
agent definitions and tools.

This tool is the sanctioned route. It lives OUTSIDE `.opencode/**` so no protected path
is used to reach a protected path, and it is run by the OWNER, not by an agent.

It is NOT a security control. The single-OS-identity model means a shell-capable agent
could write `.opencode/**` directly (no deny rule matches e.g. `python -c "open(...)"`).
This tool therefore provides DETECTION (manifest drift), AUDIT (JSONL), and ROLLBACK
(hash-verified backups) - not prevention. Prevention requires OS-level separation.

COMMANDS
--------
  --check                 verify every manifest entry against disk; exit 1 on drift
  --rebaseline            (owner) rewrite manifest.json from current disk state
  --dry-run --change ID   print unified diff + before/after hashes; write nothing
  --apply   --change ID   owner-only; back up, write atomically, update manifest, audit
  --rollback RUN_ID       restore the exact pre-images for a recorded run

SAFETY
------
  * Only paths matching `apply_allowlist` may be written.
  * Absolute paths, drive letters, UNC, `..`, and link/hardlink targets are refused.
  * `--apply` fails closed when OPENCODE_SESSION_ID is set (an agent shell).
  * Every write is same-directory temp + os.replace (atomic per file).
  * Multi-file apply is recoverable via --rollback, not transactional.
"""

from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import os
import re
import sys
import time
import uuid
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
OPENCODE = REPO / ".opencode"
MANIFEST = Path(__file__).resolve().parent / "manifest.json"
STAGING = Path(__file__).resolve().parent / "staging"
BASE = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "opencode-maint"
BACKUPS = BASE / "backups"
AUDIT = BASE / "audit.jsonl"
LOCK = BASE / ".apply.lock"


# ---------------------------------------------------------------- primitives
def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: Path) -> str:
    return sha256_bytes(p.read_bytes())


def now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def fail(msg: str, code: int = 1) -> "NoReturn":  # type: ignore[name-defined]
    print(f"REFUSED: {msg}", file=sys.stderr)
    raise SystemExit(code)


def load_manifest() -> dict:
    if not MANIFEST.exists():
        fail(f"manifest not found: {MANIFEST} (owner must run --rebaseline first)")
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def validate_rel(rel: str, allowlist: list[str]) -> str:
    """Validate a path relative to `.opencode/`. Returns normalised posix path."""
    if not rel or not isinstance(rel, str):
        fail("empty target")
    r = rel.replace("\\", "/").strip()
    if r.startswith("/") or re.match(r"^[A-Za-z]:", r) or r.startswith("//"):
        fail(f"absolute/UNC/drive path refused: {rel!r}")
    parts = r.split("/")
    if any(p in ("", ".", "..") for p in parts):
        fail(f"traversal or empty segment refused: {rel!r}")
    if not any(re.match(p, r) for p in allowlist):
        fail(f"target outside apply_allowlist: {rel!r}")
    # resolve and re-check containment after following links
    target = (OPENCODE / r).resolve()
    try:
        target.relative_to(OPENCODE.resolve())
    except ValueError:
        fail(f"target escapes .opencode after resolution: {rel!r}")
    if target.exists() and target.stat().st_nlink > 1:
        fail(f"hard-linked target refused: {rel!r}")
    return r


def protected_files(manifest: dict) -> list[str]:
    return sorted(manifest.get("files", {}).keys())


def check_drift(manifest: dict) -> list[dict]:
    drift = []
    for rel, meta in sorted(manifest.get("files", {}).items()):
        p = OPENCODE / rel
        if not p.exists():
            drift.append({"target": rel, "issue": "missing",
                          "expected": meta.get("sha256"), "actual": None})
            continue
        actual = sha256_file(p)
        if actual != meta.get("sha256"):
            drift.append({"target": rel, "issue": "hash_mismatch",
                          "expected": meta.get("sha256"), "actual": actual})
    return drift


def cmd_check(manifest: dict) -> int:
    drift = check_drift(manifest)
    if not drift:
        print(f"OK: {len(protected_files(manifest))} protected files match manifest")
        return 0
    print(f"DRIFT DETECTED in {len(drift)} file(s):", file=sys.stderr)
    for d in drift:
        print(f"  {d['target']}: {d['issue']} expected={d['expected']} actual={d['actual']}",
              file=sys.stderr)
    return 1


def cmd_rebaseline(manifest: dict) -> int:
    files = {}
    for pattern in manifest.get("protected_set", []):
        for p in sorted(OPENCODE.glob(pattern)):
            if not p.is_file():
                continue
            rel = p.relative_to(OPENCODE).as_posix()
            if ".before-" in rel:
                continue
            files[rel] = {"sha256": sha256_file(p), "bytes": p.stat().st_size}
    out = {
        "version": 1,
        "generated_utc": now_iso(),
        "apply_allowlist": manifest.get("apply_allowlist", []),
        "protected_set": manifest.get("protected_set", []),
        "files": files,
        "last_run_id": manifest.get("last_run_id"),
    }
    MANIFEST.write_text(json.dumps(out, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"REBASELINED: {len(files)} files -> {MANIFEST}")
    return 0


def read_change(change_id: str, manifest: dict) -> list[dict]:
    cdir = STAGING / change_id
    spec = cdir / "targets.json"
    if not spec.exists():
        fail(f"no staged change at {spec}")
    doc = json.loads(spec.read_text(encoding="utf-8"))
    entries = []
    for item in doc.get("targets", []):
        rel = validate_rel(item["target"], manifest["apply_allowlist"])
        staged = cdir / item["staged"]
        if not staged.exists():
            fail(f"staged file missing: {staged}")
        new = staged.read_bytes()
        target = OPENCODE / rel
        old = target.read_bytes() if target.exists() else b""
        entries.append({"rel": rel, "target": target, "old": old, "new": new,
                        "before": sha256_bytes(old) if old else None,
                        "after": sha256_bytes(new)})
    if not entries:
        fail(f"change {change_id!r} targets nothing")
    return entries


def cmd_dry_run(change_id: str, manifest: dict) -> int:
    entries = read_change(change_id, manifest)
    refused = 0
    for e in entries:
        meta = manifest.get("files", {}).get(e["rel"])
        if meta and meta["sha256"] != e["before"]:
            print(f"WOULD REFUSE {e['rel']}: pre-hash mismatch "
                  f"(manifest={meta['sha256']} disk={e['before']})", file=sys.stderr)
            refused += 1
            continue
        print(f"WOULD WRITE {e['rel']}: {e['before']} -> {e['after']}")
        old = e["old"].decode("utf-8", "replace").splitlines(keepends=True)
        new = e["new"].decode("utf-8", "replace").splitlines(keepends=True)
        sys.stdout.writelines(difflib.unified_diff(
            old, new, fromfile=f"a/.opencode/{e['rel']}", tofile=f"b/.opencode/{e['rel']}"))
    print(f"\nDRY-RUN: {len(entries) - refused} would write, {refused} refused; nothing changed")
    return 1 if refused else 0


def _acquire_lock() -> None:
    BASE.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(str(LOCK), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        fail(f"another apply holds the lock: {LOCK}")
    os.write(fd, str(os.getpid()).encode())
    os.close(fd)


def _release_lock() -> None:
    try:
        LOCK.unlink()
    except OSError:
        pass


def cmd_apply(change_id: str, manifest: dict) -> int:
    if os.environ.get("OPENCODE_SESSION_ID"):
        fail("OPENCODE_SESSION_ID is set: refusing to apply from an agent shell")
    entries = read_change(change_id, manifest)
    for e in entries:
        meta = manifest.get("files", {}).get(e["rel"])
        if meta and meta["sha256"] != e["before"]:
            fail(f"pre-hash mismatch for {e['rel']}; run --check and rebaseline deliberately")

    _acquire_lock()
    run_id = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()) + "-" + uuid.uuid4().hex[:8]
    bdir = BACKUPS / run_id
    try:
        bdir.mkdir(parents=True, exist_ok=False)
        sums = []
        for e in entries:
            if e["target"].exists():
                bp = bdir / e["rel"].replace("/", "__")
                bp.write_bytes(e["old"])
                sums.append(f"{e['before']}  {e['rel']}")
            # atomic per-file write
            e["target"].parent.mkdir(parents=True, exist_ok=True)
            tmp = e["target"].with_name(e["target"].name + f".tmp-{run_id}")
            tmp.write_bytes(e["new"])
            os.replace(tmp, e["target"])
        (bdir / "SHA256SUMS").write_text("\n".join(sums) + "\n", encoding="utf-8")

        # update manifest atomically
        for e in entries:
            manifest["files"][e["rel"]] = {"sha256": e["after"], "bytes": len(e["new"])}
        manifest["last_run_id"] = run_id
        tmpm = MANIFEST.with_name("manifest.json.tmp")
        tmpm.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        os.replace(tmpm, MANIFEST)

        AUDIT.parent.mkdir(parents=True, exist_ok=True)
        with AUDIT.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({
                "run_id": run_id, "utc": now_iso(), "mode": "apply",
                "change": change_id, "repo": str(REPO),
                "os_user": os.environ.get("USERNAME") or os.environ.get("USER"),
                "entries": [{"target": e["rel"], "before": e["before"], "after": e["after"]}
                            for e in entries],
                "backup_dir": str(bdir), "result": "ok",
            }) + "\n")
        print(f"APPLIED {len(entries)} file(s); run_id={run_id}")
        print(f"backup={bdir}")
        print(f"audit={AUDIT}")
        return 0
    finally:
        _release_lock()


def cmd_rollback(run_id: str, manifest: dict) -> int:
    bdir = BACKUPS / run_id
    sums = bdir / "SHA256SUMS"
    if not sums.exists():
        fail(f"no backup record for run {run_id!r}")
    _acquire_lock()
    try:
        for line in sums.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            want, rel = line.split("  ", 1)
            rel = validate_rel(rel, manifest["apply_allowlist"])
            src = bdir / rel.replace("/", "__")
            if not src.exists():
                fail(f"backup file missing: {src}")
            data = src.read_bytes()
            if sha256_bytes(data) != want:
                fail(f"backup hash mismatch for {rel}; refusing partial restore")
            target = OPENCODE / rel
            tmp = target.with_name(target.name + f".rb-{run_id}")
            tmp.write_bytes(data)
            os.replace(tmp, target)
            manifest["files"][rel] = {"sha256": want, "bytes": len(data)}
        MANIFEST.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n",
                            encoding="utf-8")
        AUDIT.parent.mkdir(parents=True, exist_ok=True)
        with AUDIT.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"run_id": run_id, "utc": now_iso(),
                                 "mode": "rollback", "result": "ok"}) + "\n")
        print(f"ROLLED BACK run {run_id}")
        return 0
    finally:
        _release_lock()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Owner-run .opencode maintenance patcher")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--check", action="store_true")
    g.add_argument("--rebaseline", action="store_true")
    g.add_argument("--dry-run", metavar="CHANGE_ID")
    g.add_argument("--apply", metavar="CHANGE_ID")
    g.add_argument("--rollback", metavar="RUN_ID")
    args = ap.parse_args(argv)

    manifest = load_manifest()
    if args.check:
        return cmd_check(manifest)
    if args.rebaseline:
        return cmd_rebaseline(manifest)
    if args.dry_run:
        return cmd_dry_run(args.dry_run, manifest)
    if args.apply:
        return cmd_apply(args.apply, manifest)
    if args.rollback:
        return cmd_rollback(args.rollback, manifest)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
