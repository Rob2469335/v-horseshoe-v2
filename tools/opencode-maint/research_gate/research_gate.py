"""Research-first gate — deterministic, fail-closed PLAN..VERIFIED journal chain.

Purpose
-------
Operates the operator's permanent research-first mandate (AGENTS.md §3.7.4-§3.7.6)
as a *file-based* state machine. Every research-gated operation advances through

    MISSION_CREATED -> PREFLIGHTED -> PLAN -> RESEARCH -> RECONCILED
        -> AUTHORIZED -> EXECUTING -> VERIFIED

and every transition is appended as one JSON line to a mission journal. The
journal is a hash chain: each record carries ``prev`` (hash of the prior record)
and ``record_hash`` (hash of the record itself minus the ``record_hash`` field),
so any tampered/rewritten record or chain break is detected by :func:`verify_chain`.

PREFLIGHT-FIRST lifecycle (operator platform rule)
--------------------------------------------------
The capability preflight must run LITERALLY first. MISSION_CREATED opens the
journal; the very next record PREFLIGHTED must carry a valid preflight verdict
artifact (verified file + sha256 recorded + JSON with ``ready``/``probes``/
``ran_at``) as its evidence, or the chain cannot advance to PLAN at all. A fresh
journal whose first record would be PLAN is refused. RESEARCH likewise requires
an in-chain PREFLIGHTED record. On restart/resume, ANY journal that shows
activity (PLAN or later) without a PREFLIGHTED record in its chain is refused
for every further transition and flagged by :func:`verify_chain`; recovery
requires the operator to insert the PREFLIGHTED record (fresh token + reason,
i.e. the exception path) or to open a new mission.

What this gate is and is not
----------------------------
The transition rules, guardrails and refusal cases below are *deterministic and
fail-closed*: missing/garbled input is refused, no state is written on refusal,
and the operator's one-shot token is consumed so a second use is impossible.

This module is the **persistence + verification layer**. A CI footer scanner
(tests/test_research_gate_enforcement.py) and the capability preflight probe
``gate_chain`` rely on :func:`verify_chain` against a committed/journal filesystem
state. The footer alone **cannot prevent runtime bypass**: a compromised caller
that never consults the journal can execute regardless. The runtime enforcement
is the machine's own EXECUTING-requires-AUTHORIZED check; this module supplies
the durable, verifiable record that check and the scanner are anchored to.

Guardrails (fail-closed)
------------------------
* The whole chain is KEYED: every ``record_hash`` (and the linkage via
  ``prev``) is an HMAC-SHA256 over the canonical record with the operator's
  ``SWARM_GATE_KEY``. Without that key the gate refuses token validation AND
  chain verification (a missing key never means unauthenticated acceptance),
  and a journal re-derived with plain SHA-256 cannot verify.
* Operator tokens are KEYED one-shot tokens: ``{"v", "mission",
  "operation_id", "scope", "evidence_hash", "expires_utc", "nonce", "mac"}``
  where ``mac`` is an HMAC over every other field. ``_validate_token``
  verifies the MAC (so an agent with file-write cannot mint a passing token),
  then mission/operation_id/scope against the proposal, recomputes
  ``evidence_hash`` over the CURRENT cited artifacts and checks the expiry.
* ONE-SHOT is registry-backed: every consuming record (AUTHORIZED/EXECUTING/
  exception) appends the consumed ``token_nonce`` to its authority/exception
  envelope inside the keyed chain; a token whose nonce already appears in the
  chain is refused, so a COPIED token cannot replay -- consumption is
  persistent, not just file deletion.
* TRUNCATION ANCHOR (round 10c): every successful transition also persists a
  KEYED sidecar ``<journal>.chainlen`` holding the journal's total record
  count (HMAC-SHA256 of the count with ``SWARM_GATE_KEY``), written atomically
  (tmp + ``os.replace``). :func:`verify_chain` recomputes the count from the
  records it read and REFUSES on ANY mismatch -- missing/unparseable anchor,
  count drift, or MAC drift -- with the message "journal truncated/rewritten
  (anchor mismatch) — possible token replay". This closes the coverage hole
  where a same-user file-writer holding a copy of a keyed one-shot token
  truncates the journal to before a consuming record and replays it: the
  truncated prefix still verifies because the hash chain carries no length
  anchor, so truncation must be made LOUD. RESIDUAL (documented): prevention
  of same-user replay ultimately requires the OS separation boundary
  (owner-gated access); this mechanism only makes truncation detectable and
  fails closed -- it cannot stop a user who legitimately owns the token flow.
* RECONCILED — at least one evidence artifact that *exists* at transition time
  (sha256 recorded) AND at least one SOTA ref (title + http(s) url) AND a valid
  PREFLIGHT verdict artifact among the cited evidence: a JSON file carrying
  ``ready`` (bool), ``probes`` (list) and ``ran_at`` (timestamp). Missing,
  unreadable, malformed, wrong-typed or stale (sha256 differs from what RESEARCH
  recorded) -> refused, nothing written. A ``ready:false`` verdict is ACCEPTED
  as evidence: the gate records the preflight boundary (missing
  prerequisites / failed required probes) in the record's
  ``reconciliation.notes`` so the AUTHORIZED decision can weigh the boundary;
  the mission may proceed research-only. This enforces the operator's
  PREFLIGHT-FIRST platform rule architecturally, across missions/sessions/
  restarts: no mission can reach RECONCILED without a preflight verdict on file.
* AUTHORIZED — additionally requires an operator one-shot token file created at
  the moment of authorization. The token is a JSON file (invented out-of-band,
  one per operation, never stored in the journal) of the form
  ``{"v": 1, "mission", "operation_id", "scope", "evidence_hash",
  "expires_utc", "nonce", "mac"}`` (keyed one-shot; see below).
  transition() validates mission/operation_id/scope against the proposal,
  recomputes ``evidence_hash`` over the CURRENT cited artifacts, checks
  ``expires_utc`` is in the future and the file is well-formed, records ONLY
  ``token_sha256`` + ``token_nonce`` + binding fields + ``expires_utc``
  (never the token content; the nonce is the persistent one-shot registry),
  then consumes the file atomically (compare-and-delete inside the journal lock),
  so two concurrent uses yield exactly one success.
* EXECUTING — requires an in-chain AUTHORIZED record, an unchanged proposal
  (same path -> same sha256 as recorded at AUTHORIZED), AND a fresh operator
  one-shot token (the operator's go-ahead for this execution, validated with the
  same bindings and consumed); the EXECUTING record carries the same
  ``authority`` envelope the AUTHORIZED record did. A changed proposal refusals
  unless a NEW token is authorized.
* VERIFIED — requires EXECUTING in chain + at least one verification artifact
  existing at transition time.
* Exception path (``reason`` given) — can never be silent: the same operator
  one-shot token PLUS an operator-written reason string are required; module
  refuses without them; records ``exception = {token_sha256, reason, granted_ts}``
  and consumes the token.

Record schema (one JSON line per transition)
--------------------------------------------
{"v": 1, "operation_id", "phase", "ts_utc", "actor",
 "evidence": [{"path", "sha256", "label"}],
 "sota_refs": [{"title", "url"}],
 "reconciliation": {"notes", "labels": [...]},
 "authority": null | {"token_sha256", "scope", "expires_utc"},
 "exception": null | {"token_sha256", "reason", "granted_ts"},
 "prev": "<sha256 of prior record>" | null,
 "record_hash": "<sha256 of this record without the record_hash field>"}

CLI contract (preflight-compatible)
-----------------------------------
``python research_gate.py --mission M --op O --phase PHASE [--evidence p:l ...]
[--sota title:url ...] [--token FILE] [--verification p:l ...]
[--exception-reason R] [--verify]``
prints ONE JSON object to stdout and exits 0 (ok) or 1 (refused / verify failed).
Journal default: <repo>/.opencode/evidence/<mission>/gate/journal.jsonl,
overridable with ``--journal`` or the ``RESEARCH_GATE_JOURNAL`` env var.
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import sys
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

STATE_MACHINE = (
    "MISSION_CREATED", "PREFLIGHTED", "PLAN", "RESEARCH", "RECONCILED",
    "AUTHORIZED", "EXECUTING", "VERIFIED",
)
TERMINAL_PHASE = "VERIFIED"

# phase -> the phase that must be the last record for this transition to be legal
_REQUIRED_PREV = {
    "MISSION_CREATED": None,  # opening record of a fresh (empty) journal
    "PREFLIGHTED": "MISSION_CREATED",
    "PLAN": "PREFLIGHTED",
    "RESEARCH": "PLAN",
    "RECONCILED": "RESEARCH",
    "AUTHORIZED": "RECONCILED",
    "EXECUTING": "AUTHORIZED",
    "VERIFIED": "EXECUTING",
}

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_JOURNAL_REL = Path(".opencode") / "evidence"


# canonical serialisation used for every hash in this module
def _canon(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# --------------------------------------------------------------------------
# gate key — SWARM_GATE_KEY, loaded once, fail-closed when absent
# --------------------------------------------------------------------------
_GATE_KEY_ENV = "SWARM_GATE_KEY"
_GATE_KEY: bytes | None = None
_GATE_KEY_LOADED = False


def _gate_key() -> bytes | None:
    """Return the SWARM_GATE_KEY material, loaded ONCE on the first call.

    Absence is NEVER unauthenticated acceptance: every consumer treats a None
    key as fail-closed (token validation and chain verification REFUSE). Tests
    and tooling pin the key explicitly with :func:`_set_gate_key`.
    """
    global _GATE_KEY, _GATE_KEY_LOADED
    if not _GATE_KEY_LOADED:
        value = os.environ.get(_GATE_KEY_ENV)
        _GATE_KEY = value.encode("utf-8") if value else None
        _GATE_KEY_LOADED = True
    return _GATE_KEY


def _set_gate_key(value: str | None) -> None:
    """Pin or clear the gate key (test/operator seam; takes precedence over
    the environment and the once-only load)."""
    global _GATE_KEY, _GATE_KEY_LOADED
    _GATE_KEY = value.encode("utf-8") if value else None
    _GATE_KEY_LOADED = True


def _require_key() -> bytes:
    """Return the gate key or raise (fail closed: no unauthenticated path)."""
    key = _gate_key()
    if key is None:
        raise ValueError(
            f"{_GATE_KEY_ENV} is not set; the research gate refuses (fail closed)"
        )
    return key


def _keyed_hash(body) -> str:
    """HMAC-SHA256 of the canonical body with the gate key (fail closed).

    Replaces the previously unkeyed SHA-256 for ``record_hash``/``prev``:
    an agent with file-write can recompute plain SHA-256, but cannot re-derive
    a keyed MAC, so rewritten records and re-derived journals are detected.
    """
    if isinstance(body, dict):
        body = _canon(body)
    if isinstance(body, str):
        body = body.encode("utf-8")
    return hmac.new(_require_key(), body, hashlib.sha256).hexdigest()


def _utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _hash_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def journal_path(mission: str, journal_flag: str | None = None) -> Path:
    """Resolve the mission journal path: --journal > env > default root."""
    if journal_flag:
        return Path(journal_flag)
    env = os.environ.get("RESEARCH_GATE_JOURNAL")
    if env:
        return Path(env)
    if not mission:
        raise ValueError("mission required to resolve the default journal path")
    return REPO_ROOT / DEFAULT_JOURNAL_REL / mission / "gate" / "journal.jsonl"


# --------------------------------------------------------------------------
# locking — one in-process lock per journal + a file lock on the journal so
# the token compare-and-delete and the record append are one critical section
# --------------------------------------------------------------------------
_THREAD_LOCKS: dict[str, threading.Lock] = {}
_THREAD_LOCKS_GUARD = threading.Lock()
LOCK_STALE_SECONDS = 30.0


def _thread_lock(journal: Path) -> threading.Lock:
    key = str(journal.resolve())
    with _THREAD_LOCKS_GUARD:
        return _THREAD_LOCKS.setdefault(key, threading.Lock())


class _JournalFileLock:
    """Exclusive-create lockfile next to the journal, with stale-lock recovery."""

    def __init__(self, journal: Path):
        self._lockpath = Path(str(journal) + ".lock")
        self._fd = None

    def __enter__(self) -> "_JournalFileLock":
        self._lockpath.parent.mkdir(parents=True, exist_ok=True)
        deadline = time.time() + 10.0
        while True:
            try:
                self._fd = os.open(
                    self._lockpath, os.O_CREAT | os.O_EXCL | os.O_WRONLY
                )
                os.write(self._fd, f"{os.getpid()} {time.time()}\n".encode())
                return self
            except FileExistsError:
                try:
                    if time.time() - self._lockpath.stat().st_mtime > LOCK_STALE_SECONDS:
                        self._lockpath.unlink(missing_ok=True)
                        continue
                except OSError:
                    pass
                if time.time() > deadline:
                    raise RuntimeError(f"could not acquire journal lock: {self._lockpath}")
                time.sleep(0.02)

    def __exit__(self, *exc) -> None:
        if self._fd is not None:
            os.close(self._fd)
            self._fd = None
        self._lockpath.unlink(missing_ok=True)


# --------------------------------------------------------------------------
# journal I/O + chain verification
# --------------------------------------------------------------------------
# --------------------------------------------------------------------------
# terminal truncation anchor — keyed count sidecar (<journal>.chainlen)
# --------------------------------------------------------------------------
def _chainlen_path(journal: Path) -> Path:
    """Sidecar path for the keyed count anchor (sits next to the journal)."""
    return Path(str(journal) + ".chainlen")


def _anchor_mac(count: int) -> str:
    """HMAC-SHA256 of the canonical count string with ``SWARM_GATE_KEY``."""
    return hmac.new(
        _require_key(), f"{count}\n".encode("utf-8"), hashlib.sha256
    ).hexdigest()


def _write_anchor(journal: Path, count: int) -> None:
    """Atomically persist the keyed count anchor after a successful append.

    tmp + ``os.replace``: a torn/partial anchor file is never observable.
    Readers fail closed on ANY mismatch anyway; we simply never leave one to
    be read.
    """
    anchor = _chainlen_path(journal)
    tmp = Path(str(anchor) + ".tmp")
    tmp.write_text(f"{count}\n{_anchor_mac(count)}\n", encoding="utf-8")
    os.replace(tmp, anchor)


def _anchor_errors(journal: Path, count: int) -> list[str]:
    """Fail-closed check that the keyed count anchor equals ``count``.

    Returns [] when the on-disk anchor is present, well-formed, its count
    equals ``count`` and its keyed MAC verifies. ANY other state — missing
    anchor, malformed content, count drift (truncation/rewrite) or MAC drift
    (tampering) — returns the single truncation message; the anchor has no
    legitimate alternative state. Never raises.
    """
    message = (
        "journal truncated/rewritten (anchor mismatch) — possible token replay"
    )
    anchor = _chainlen_path(journal)
    try:
        lines = anchor.read_text(encoding="utf-8").splitlines()
        if len(lines) != 2:
            return [message]
        claimed = int(lines[0].strip())
        mac = lines[1].strip()
    except (OSError, ValueError):
        return [message]
    if claimed != count:
        return [message]
    try:
        expected = _anchor_mac(count)
    except ValueError:
        return [message]  # key absent: fail closed like the rest of verify_chain
    if not hmac.compare_digest(mac, expected):
        return [message]
    return []


def _read_records(journal: Path) -> list[dict]:
    """Read journal lines into dicts. Raises on unparseable lines."""
    if not journal.is_file():
        return []
    records = []
    for line_no, line in enumerate(journal.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"journal line {line_no} is not JSON: {exc}") from exc
        if not isinstance(record, dict):
            raise ValueError(f"journal line {line_no} is not a JSON object")
        records.append(record)
    return records


def _verify_record_hash(record: dict) -> list[str]:
    errors = []
    required = {
        "v", "operation_id", "phase", "ts_utc", "actor", "evidence",
        "sota_refs", "reconciliation", "authority", "exception", "prev",
        "record_hash",
    }
    missing = required - set(record)
    if missing:
        return [f"record missing keys: {sorted(missing)}"]
    if record.get("v") != 1:
        errors.append("record v != 1")
    if record.get("phase") not in STATE_MACHINE:
        errors.append(f"unknown phase: {record.get('phase')!r}")
    if not isinstance(record.get("record_hash"), str) or len(record["record_hash"]) != 64:
        errors.append("record_hash missing or not sha256-shaped")
        return errors
    body = {k: v for k, v in record.items() if k != "record_hash"}
    expected = _keyed_hash(body)
    if record["record_hash"] != expected:
        errors.append("record_hash does not match record content (tampered/rewritten)")
    return errors


def verify_chain(journal: str | Path | list[dict]) -> tuple[bool, list[str]]:
    """Verify a journal's keyed hash chain. Returns (ok, errors).

    Accepts a journal path (must exist) or an in-memory list of record dicts.
    Any tampered/rewritten record or chain break -> (False, reasons). Records
    are keyed with the SWARM_GATE_KEY MAC (fail-closed): a journal with
    records cannot verify when the key is absent, and a re-derived journal
    (plain SHA-256 recomputation) fails the keyed check.

    Round 10c: for a journal PATH the record count is additionally checked
    against the keyed terminal anchor (<journal>.chainlen) persisted at the
    last successful transition. A same-user file-writer who truncates the
    journal to before a consuming record leaves the shorter chain internally
    valid, so the count anchor is what makes truncation LOUD.
    """
    errors: list[str] = []
    if isinstance(journal, (str, Path)):
        path = Path(journal)
        if not path.is_file():
            return False, [f"journal does not exist: {path}"]
        try:
            records = _read_records(path)
        except ValueError as exc:
            return False, [str(exc)]
    else:
        records = list(journal)

    if not records:
        return True, []

    if _gate_key() is None:
        return False, [
            f"{_GATE_KEY_ENV} is not set; chain verification refused (fail closed)"
        ]

    for idx, record in enumerate(records):
        for err in _verify_record_hash(record):
            errors.append(f"record[{idx}] {err}")
        prev = record.get("prev")
        if idx == 0:
            if prev is not None and prev != "":
                errors.append(f"record[{idx}] first record prev must be null")
        else:
            if prev != records[idx - 1].get("record_hash"):
                errors.append(f"record[{idx}] prev does not chain to record[{idx-1}]")

    # state machine sequencing must be exact
    for idx, record in enumerate(records):
        phase = record.get("phase")
        expected_prev = _REQUIRED_PREV.get(phase)
        if idx == 0:
            if expected_prev is not None:
                errors.append(f"record[{idx}] phase {phase!r} cannot start the chain")
        else:
            if records[idx - 1].get("phase") != expected_prev:
                errors.append(
                    f"record[{idx}] phase {phase!r} requires prior "
                    f"{expected_prev!r}, journal has {records[idx - 1].get('phase')!r}"
                )

    # PREFLIGHT-FIRST resume rule: any journal with activity (PLAN or later)
    # must carry a PREFLIGHTED record in the chain, or it can never continue.
    activity_start = STATE_MACHINE.index("PLAN")
    activity = [r for r in records if r.get("phase") in set(STATE_MACHINE[activity_start:])]
    has_preflight = any(r.get("phase") == "PREFLIGHTED" for r in records)
    if activity and not has_preflight:
        errors.append(
            "journal shows activity (PLAN+) but is missing the required "
            "PREFLIGHTED record"
        )

    # RT round 10c: keyed count anchor (path form only; the in-memory list
    # form is used by transition() which checks the anchor separately).
    if isinstance(journal, (str, Path)):
        errors.extend(_anchor_errors(path, len(records)))

    return (not errors), errors


# --------------------------------------------------------------------------
# evidence / sota normalisation
# --------------------------------------------------------------------------
def _split_path_label(item) -> tuple[str, str]:
    """Accept ``path:label`` strings, tuples, or bare paths.

    Windows drive colons are preserved: the item is split on the LAST colon only
    when the part after it contains no path separator.
    """
    if isinstance(item, (tuple, list)) and len(item) >= 2:
        return str(item[0]), str(item[1])
    if isinstance(item, dict):
        return str(item["path"]), str(item.get("label") or "")
    s = str(item)
    if ":" in s:
        head, tail = s.rsplit(":", 1)
        if "/" not in tail and "\\" not in tail and head:
            return head, tail
    return s, Path(s).stem


def _evidence_entries(items, label_prefix: str = "") -> list[dict]:
    """Hash every artifact NOW (file must exist -> else refuse). Sorted by path."""
    entries = []
    for item in items or []:
        path, label = _split_path_label(item)
        label = label or Path(path).stem
        if label_prefix:
            label = f"{label_prefix}:{label}"
        if not path or not Path(path).is_file():
            raise ValueError(f"evidence artifact does not exist: {path!r}")
        entries.append({"path": str(path), "sha256": _hash_file(path), "label": label})
    return sorted(entries, key=lambda e: e["path"])


# A valid PREFLIGHT verdict artifact: JSON with ready:bool, probes:list, ran_at
_PREFLIGHT_KEYS = {"ready", "probes", "ran_at"}


def _parse_preflight_verdict(path: str | Path):
    """Parse a preflight verdict artifact. Returns the parsed dict or None if the
    file is not a well-formed preflight verdict (missing/absent/not file)."""
    p = Path(path)
    if not p.is_file():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    if not _PREFLIGHT_KEYS.issubset(data.keys()):
        return None
    if not isinstance(data.get("ready"), bool):
        return None
    if not isinstance(data.get("probes"), list) or not isinstance(
        data.get("ran_at"), str
    ):
        return None
    return data


def _preflight_entry(evidence_entries: list[dict]):
    """Return the first evidence entry whose artifact is a valid preflight
    verdict, else None."""
    for entry in evidence_entries:
        verdict = _parse_preflight_verdict(entry["path"])
        if verdict is not None:
            return entry, verdict
    return None, None


def evidence_hash(entries: list[dict]) -> str:
    """Binding hash over the cited artifacts: sorted (path, sha256) pairs.

    Labels are display metadata and are deliberately excluded so the hash is
    stable regardless of how the same artifacts are labelled at mint time.
    """
    pairs = sorted((e["path"], e["sha256"]) for e in entries)
    return _sha256_hex(_canon(pairs).encode())


def _sota_refs(items) -> list[dict]:
    """Normalise ``title:url`` / title+url pairs; validate title + http(s) url."""
    refs = []
    for item in items or []:
        if isinstance(item, (tuple, list)) and len(item) >= 2:
            title, url = str(item[0]), str(item[1])
        elif isinstance(item, dict):
            title, url = str(item.get("title") or ""), str(item.get("url") or "")
        else:
            s = str(item)
            low = s.lower()
            pos = low.find("http://")
            pos2 = low.find("https://")
            if pos < 0 or (0 <= pos2 < pos):
                pos = pos2
            if pos < 0 or (pos == 0 and not s[:pos].strip()):
                # bare URL with no title
                if s.startswith("http://") or s.startswith("https://"):
                    raise ValueError(f"sota ref needs a title before the url: {item!r}")
                title, url = s, ""
            else:
                title, url = s[:pos].rstrip(" :"), s[pos:]
        if not title.strip() or not url.strip():
            raise ValueError(f"invalid sota ref (title + url required): {item!r}")
        if not (url.startswith("http://") or url.startswith("https://")):
            raise ValueError(f"sota url must be http(s): {url!r}")
        refs.append({"title": title.strip(), "url": url.strip()})
    return refs


# --------------------------------------------------------------------------
# operator token — keyed one-shot token with nonce + MAC
# --------------------------------------------------------------------------
def _parse_expires(expires_utc: str) -> datetime:
    ts = expires_utc.strip().replace("Z", "+00:00")
    return datetime.fromisoformat(ts)


# The token fields covered by the keyed MAC (the ``mac`` field itself is
# never part of its own cover).
_TOKEN_MAC_FIELDS = (
    "v", "mission", "operation_id", "scope", "evidence_hash", "expires_utc",
    "nonce",
)


def _token_mac_payload(token: dict) -> str:
    return _canon({k: token[k] for k in _TOKEN_MAC_FIELDS if k in token})


def _token_mac(token: dict, key: bytes) -> str:
    return hmac.new(
        key, _token_mac_payload(token).encode("utf-8"), hashlib.sha256
    ).hexdigest()


def mint_token(mission: str, op: str, scope: str, evidence_hash: str,
               expires_utc: str, nonce: str | None = None,
               key: bytes | None = None) -> dict:
    """Mint a KEYED one-shot operator token (test/tooling stand-in).

    The token is signed with the gate key (SWARM_GATE_KEY when ``key`` is
    None). Without a key the mint refuses: an unsigned token could never pass
    :func:`_validate_token`, so there is no unauthenticated mint path.
    """
    if key is None:
        key = _gate_key()
    if key is None:
        raise ValueError(
            f"cannot mint a signed token without {_GATE_KEY_ENV} (fail closed)"
        )
    token = {
        "v": 1,
        "mission": mission,
        "operation_id": op,
        "scope": scope,
        "evidence_hash": evidence_hash,
        "expires_utc": expires_utc,
        "nonce": nonce or uuid.uuid4().hex,
    }
    token["mac"] = _token_mac(token, key)
    return token


def _validate_token(path: str | Path | None, mission: str, op: str,
                    evidence_entries: list[dict]) -> tuple[dict, str]:
    """Validate the operator one-shot token. Returns (parsed_token, token_sha256).

    Raises ValueError with a refusal reason on every failure. The token is
    REQUIRED to carry a ``nonce`` and a keyed ``mac`` over all token fields
    (v/mission/op/scope/evidence_hash/expires_utc/nonce); with no gate key the
    MAC cannot be verified and the token is REFUSED (fail closed). The file
    content is hashed only (canonical form); token content is never
    returned/recorded except the nonce, which the caller records so a consumed
    one-shot token can never replay.
    """
    if not path:
        raise ValueError("operator token required")
    token_path = Path(path)
    if not token_path.is_file():
        raise ValueError("operator token file missing (consumed or never created)")
    try:
        raw = token_path.read_text(encoding="utf-8")
        token = json.loads(raw)
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"token file unreadable/malformed: {exc}") from exc
    if not isinstance(token, dict):
        raise ValueError("token is not a JSON object")
    if token.get("v") != 1:
        raise ValueError("token v != 1")
    key = _require_key()
    nonce = token.get("nonce")
    if not isinstance(nonce, str) or not nonce.strip():
        raise ValueError("token nonce missing (one-shot token must carry a nonce)")
    claimed_mac = token.get("mac")
    expected_mac = _token_mac(token, key)
    if not isinstance(claimed_mac, str) or not hmac.compare_digest(
        claimed_mac, expected_mac
    ):
        raise ValueError("token MAC mismatch (unsigned/forged token refused)")
    if token.get("mission") != mission:
        raise ValueError(f"token bound to mission {token.get('mission')!r}, not {mission!r}")
    if token.get("operation_id") != op:
        raise ValueError(
            f"token bound to operation {token.get('operation_id')!r}, not {op!r}"
        )
    if token.get("scope") != op:
        raise ValueError(f"token scope {token.get('scope')!r} does not match op {op!r}")
    try:
        if _parse_expires(str(token.get("expires_utc", ""))) <= datetime.now(timezone.utc):
            raise ValueError("token expired")
    except (ValueError, TypeError) as exc:
        raise ValueError(f"token expires_utc invalid/expired: {exc}") from exc
    expected_hash = evidence_hash(evidence_entries)
    if token.get("evidence_hash") != expected_hash:
        raise ValueError(
            "token evidence_hash does not match current evidence (proposal changed)"
        )
    token_sha = _sha256_hex(_canon(token).encode())
    return token, token_sha


def _consumed_nonces(records: list[dict]) -> set:
    """Nonces already consumed by records in the chain (one-shot registry).

    AUTHORIZED/EXECUTING/exception records append ``token_nonce`` to their
    authority/exception envelope, so consumption is PERSISTENT in the keyed
    chain: a copied token re-presented with the same nonce is refused even
    when its file still exists.
    """
    consumed: set = set()
    for record in records:
        for envelope in ("authority", "exception"):
            value = record.get(envelope)
            if isinstance(value, dict) and value.get("token_nonce"):
                consumed.add(value["token_nonce"])
    return consumed


# --------------------------------------------------------------------------
# transition
# --------------------------------------------------------------------------
def transition(mission: str, op: str, phase: str, evidence_paths=None,
               sota_refs=None, token_path=None, verification_paths=None,
               reason: str | None = None):
    """Advance the mission journal by one phase. Returns (ok, record_or_error).

    On success: (True, record_dict). On refusal: (False, {"error": reason}) and
    NOTHING is written (no journal append, no token consumption). Excepting the
    AUTHORIZED success path, which consumes the token. PURE/deterministic with
    respect to (inputs + current journal + filesystem evidence state).
    """
    mission = (mission or "").strip()
    op = (op or "").strip()
    phase = (phase or "").strip()
    if not mission:
        return False, {"error": "mission required"}
    if not op:
        return False, {"error": "op required"}
    if phase not in STATE_MACHINE:
        return False, {"error": f"phase must be one of {list(STATE_MACHINE)}"}
    journal = journal_path(mission)

    exception_path = reason is not None
    if exception_path and not (reason or "").strip():
        return False, {"error": "exception path requires an operator reason string"}

    with _thread_lock(journal):
        with _JournalFileLock(journal):
            try:
                records = _read_records(journal)
                # prior tamper/rewrite must refuse the NEXT transition
                ok, chain_errors = verify_chain(records)
                if not ok:
                    return False, {"error": f"prior journal invalid: {'; '.join(chain_errors)}"}
                # RT round 10c: the on-disk count must equal the keyed anchor
                # written at the last successful transition — a journal
                # truncated to a still-valid prefix must refuse before append.
                # A fresh journal (no records) has no anchor yet: nothing can
                # have been truncated, so the check only binds non-empty state.
                if records:
                    anchor_errors = _anchor_errors(journal, len(records))
                    if anchor_errors:
                        return False, {
                            "error": f"prior journal invalid: {'; '.join(anchor_errors)}"
                        }

                # terminal phase: nothing may follow VERIFIED
                if records and records[-1].get("phase") == TERMINAL_PHASE:
                    return False, {"error": f"{TERMINAL_PHASE} is terminal"}

                required_prev = _REQUIRED_PREV[phase]
                if phase != "MISSION_CREATED":
                    if not records or records[-1].get("phase") != required_prev:
                        return False, {
                            "error": f"{phase} requires an in-chain {required_prev} record"
                        }
                elif records:
                    return False, {"error": "MISSION_CREATED must be the first record"}

                # RESTART/RESUME fail-closed rule: a journal showing activity
                # (PLAN or later) without an in-chain PREFLIGHTED record is
                # refused for EVERY further transition (nothing may continue).
                # A missing PREFLIGHTED record cannot be retrofitted into a hash
                # chain, so the only remediation is a NEW mission.
                _activity_phases = set(
                    STATE_MACHINE[STATE_MACHINE.index("PLAN"):]
                )
                if phase != "MISSION_CREATED":
                    has_activity = any(
                        r.get("phase") in _activity_phases for r in records
                    )
                    has_preflight = any(
                        r.get("phase") == "PREFLIGHTED" for r in records
                    )
                    if has_activity and not has_preflight:
                        return False, {
                            "error": "resumed journal shows activity (PLAN+) but "
                            "lacks a PREFLIGHTED record; cannot continue — "
                            "preflight must be the FIRST step after mission "
                            "creation, so open a new mission"
                        }

                evidence_entries: list[dict] = []
                sota_entries: list[dict] = []
                verification_entries: list[dict] = []

                # PREFLIGHTED: the evidence list MUST carry a valid preflight
                # verdict artifact (existing file, sha256 recorded, ready/probes/
                # ran_at JSON). Fail-closed: missing/unreadable/malformed ->
                # refused, nothing written.
                if phase == "PREFLIGHTED":
                    try:
                        evidence_entries = _evidence_entries(evidence_paths)
                    except ValueError as exc:
                        return False, {"error": str(exc)}
                    pf_entry, pf_verdict = _preflight_entry(evidence_entries)
                    if pf_entry is None:
                        return False, {
                            "error": "PREFLIGHTED requires a valid PREFLIGHT "
                            "verdict artifact in evidence (JSON with "
                            "ready/probes/ran_at); run capability_preflight first"
                        }
                    if pf_verdict.get("ready") is False:
                        # ready:false is still ACCEPTED and recorded (the gate
                        # records the boundary); the mission may proceed to PLAN.
                        pass

                # RECONCILED + AUTHORIZED: evidence + sota guardrails
                if phase in ("RECONCILED", "AUTHORIZED"):
                    try:
                        evidence_entries = _evidence_entries(evidence_paths)
                        sota_entries = _sota_refs(sota_refs)
                    except ValueError as exc:
                        return False, {"error": str(exc)}
                    if not evidence_entries:
                        return False, {
                            "error": f"{phase} requires >=1 existing evidence artifact"
                        }
                    if not sota_entries:
                        return False, {
                            "error": f"{phase} requires >=1 sota ref (title + http(s) url)"
                        }
                    # PREFLIGHT-FIRST (operator platform rule): the evidence list
                    # must contain a valid preflight verdict artifact; fail-closed.
                    if phase == "RECONCILED":
                        pf_entry, pf_verdict = _preflight_entry(evidence_entries)
                        if pf_entry is None:
                            return False, {
                                "error": "RECONCILED requires a PREFLIGHT verdict "
                                "artifact in evidence (JSON with ready/probes/ran_at); "
                                "run capability_preflight first"
                            }
                        # staleness: the PREFLIGHTED record recorded this artifact's
                        # sha at preflight time; a changed file since then -> refuse.
                        pf_records = [r for r in records if r.get("phase") == "PREFLIGHTED"]
                        if pf_records:
                            prior = pf_records[-1].get("evidence") or []
                            prior_shas = {e["path"]: e["sha256"] for e in prior}
                            if pf_entry["path"] in prior_shas and (
                                prior_shas[pf_entry["path"]] != pf_entry["sha256"]
                            ):
                                return False, {
                                    "error": "preflight verdict artifact sha256 "
                                    "changed since PREFLIGHTED (stale/tampered)"
                                }
                _preflight_boundary: dict | None = None
                if phase in ("PREFLIGHTED", "RECONCILED"):
                    _pf_entry, _pf_verdict = _preflight_entry(evidence_entries)
                    if _pf_entry is not None and _pf_verdict is not None:
                        _preflight_boundary = {
                            "ready": _pf_verdict.get("ready"),
                            "ran_at": _pf_verdict.get("ran_at"),
                            "missing_prerequisites": [
                                p.get("name") for p in _pf_verdict.get("probes", [])
                                if isinstance(p, dict)
                                and p.get("required") is True
                                and p.get("result") != "PASS"
                            ],
                        }

                # VERIFIED: verification artifacts
                if phase == "VERIFIED":
                    try:
                        verification_entries = _evidence_entries(
                            verification_paths, label_prefix="verification"
                        )
                    except ValueError as exc:
                        return False, {"error": str(exc)}
                    if not verification_entries:
                        return False, {
                            "error": "VERIFIED requires >=1 verification artifact"
                        }

                # EXECUTING: proposal-change invalidation + in-chain AUTHORIZED
                if phase == "EXECUTING":
                    try:
                        current_entries = _evidence_entries(evidence_paths or [])
                    except ValueError as exc:
                        return False, {"error": str(exc)}
                    auth_records = [r for r in records if r.get("phase") == "AUTHORIZED"]
                    if not auth_records:
                        return False, {
                            "error": "EXECUTING requires an in-chain AUTHORIZED record"
                        }
                    authorized = auth_records[-1]
                    expected = {
                        e["path"]: e["sha256"] for e in authorized.get("evidence", [])
                    }
                    current = {e["path"]: e["sha256"] for e in current_entries}
                    if current != expected:
                        return False, {
                            "error": "proposal evidence changed since AUTHORIZED; "
                            "re-authorize with a new token before EXECUTING"
                        }
                    evidence_entries = current_entries

                # operator authorization (AUTHORIZED / EXECUTING phase, or exception)
                authority: dict | None = None
                exception: dict | None = None
                token_sha: str | None = None
                token_nonce: str | None = None
                if exception_path:
                    try:
                        _token, token_sha = _validate_token(
                            token_path, mission, op, evidence_entries
                        )
                    except ValueError as exc:
                        return False, {"error": f"exception token rejected: {exc}"}
                    token_nonce = _token.get("nonce")
                    if token_nonce in _consumed_nonces(records):
                        return False, {
                            "error": "token nonce already consumed (one-shot "
                            "token replay refused)"
                        }
                    exception = {
                        "token_sha256": token_sha,
                        "token_nonce": token_nonce,
                        "reason": reason.strip(),
                        "granted_ts": _utcnow(),
                    }
                elif phase in ("AUTHORIZED", "EXECUTING"):
                    try:
                        _token, token_sha = _validate_token(
                            token_path, mission, op, evidence_entries
                        )
                    except ValueError as exc:
                        return False, {"error": f"token rejected: {exc}"}
                    token_nonce = _token.get("nonce")
                    if token_nonce in _consumed_nonces(records):
                        return False, {
                            "error": "token nonce already consumed (one-shot "
                            "token replay refused)"
                        }
                    authority = {
                        "token_sha256": token_sha,
                        "token_nonce": token_nonce,
                        "scope": op,
                        "expires_utc": _token.get("expires_utc"),
                    }

                actor = (
                    os.environ.get("RESEARCH_GATE_ACTOR")
                    or os.environ.get("USERNAME")
                    or "unknown"
                )
                if phase == "VERIFIED":
                    labels = ["PROVEN"]
                elif phase in ("PREFLIGHTED", "RECONCILED", "AUTHORIZED", "EXECUTING"):
                    labels = ["SUPPORTED"]
                else:
                    labels = []

                notes = (
                    f"guardrails: evidence={len(evidence_entries)} "
                    f"sota={len(sota_entries)} "
                    f"verification={len(verification_entries)}"
                )
                if _preflight_boundary is not None:
                    notes += (
                        f"; preflight ready={_preflight_boundary['ready']} "
                        f"ran_at={_preflight_boundary['ran_at']} "
                        f"missing_prerequisites="
                        f"{_preflight_boundary['missing_prerequisites']}"
                    )

                record = {
                    "v": 1,
                    "operation_id": op,
                    "phase": phase,
                    "ts_utc": _utcnow(),
                    "actor": actor,
                    "evidence": evidence_entries + verification_entries,
                    "sota_refs": sota_entries,
                    "reconciliation": {
                        "notes": notes,
                        "labels": labels,
                    },
                    "authority": authority,
                    "exception": exception,
                    "prev": records[-1]["record_hash"] if records else None,
                }
                record["record_hash"] = _keyed_hash(
                    {k: v for k, v in record.items() if k != "record_hash"}
                )

                # consume the token BEFORE appending (fail-closed direction: a
                # deleted token can never replay; a failed append surfaces and the
                # operator re-mints)
                if token_sha is not None:
                    token_file = Path(token_path)
                    if token_file.is_file():
                        token_file.unlink()

                journal.parent.mkdir(parents=True, exist_ok=True)
                with open(journal, "a", encoding="utf-8") as fh:
                    fh.write(json.dumps(record, sort_keys=False) + "\n")
                    fh.flush()
                # RT round 10c: persist the keyed count anchor atomically — the
                # total record count AFTER this append. Failing closed on a
                # torn write is the safe direction (next verify refuses).
                _write_anchor(journal, len(records) + 1)
                return True, record

            except (OSError, ValueError) as exc:
                return False, {"error": f"transition failed: {exc}"}


# --------------------------------------------------------------------------
# CLI (preflight-compatible: JSON stdout + exit 0/1)
# --------------------------------------------------------------------------
def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="research-first gate")
    parser.add_argument("--journal", default=None, help="explicit journal path")
    parser.add_argument("--mission", default="")
    parser.add_argument("--op", default="")
    parser.add_argument("--phase", default="")
    parser.add_argument("--evidence", action="append", default=[],
                        help="repeatable path:label")
    parser.add_argument("--sota", action="append", default=[],
                        help="repeatable title:url")
    parser.add_argument("--token", default=None)
    parser.add_argument("--verification", action="append", default=[],
                        help="repeatable path:label (VERIFIED phase)")
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--exception-reason", default=None)
    parser.add_argument("--actor", default=None)
    args = parser.parse_args(argv)
    if args.actor:
        os.environ["RESEARCH_GATE_ACTOR"] = args.actor

    if args.verify:
        try:
            journal = journal_path(args.mission, args.journal)
            ok, errors = verify_chain(journal)
        except (ValueError, OSError) as exc:
            print(json.dumps({"ok": False, "errors": [str(exc)]}))
            return 1
        print(json.dumps({"ok": ok, "errors": errors}))
        return 0 if ok else 1

    try:
        ok, payload = transition(
            mission=args.mission,
            op=args.op,
            phase=args.phase,
            evidence_paths=args.evidence,
            sota_refs=args.sota,
            token_path=args.token,
            verification_paths=args.verification,
            reason=args.exception_reason,
        )
    except (ValueError, OSError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 1
    if ok:
        print(json.dumps({"ok": True, "record": payload}))
        return 0
    print(json.dumps({"ok": False, "error": payload.get("error")}))
    return 1


if __name__ == "__main__":
    sys.exit(main())