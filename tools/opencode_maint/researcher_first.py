#!/usr/bin/env python3
"""Researcher-first enforcement — Level 2 (record) and Level 3 (detect).

Mission: missions/2026-11-19-oaep-horseshoe-sota/MISSION.md §4.

WHY
---
OAEP requires DETECT -> DELEGATE RESEARCHER -> VERIFY EXECUTION -> RECONCILE ->
REPAIR -> TEST -> INDEPENDENT REVIEW -> RECORD EVIDENCE. Documentation alone does
not enforce it (AGENTS.md §3.7.6 is explicitly "not harness-enforced"). This module
provides the two levels that ARE implementable inside the repository:

  Level 2 (record): a strict JSONL ledger schema with validation.
  Level 3 (detect): a detector that uses OpenCode session evidence to reject a
  repair that has no earlier, completed, same-parent Researcher session.

HONEST LIMITS (see docstrings): a session record proves a session existed and
completed; it does NOT prove the investigation was meaningful, nor that the repair
reconciled it. A local database is agent-writable and is not a protected audit
source. Level 4 (runtime gate at the tool boundary) is NOT implemented here.

USAGE
  python tools/opencode-maint/researcher_first.py --validate <ledger.jsonl>
  python tools/opencode-maint/researcher_first.py --db <opencode.db> --repair-session <id>
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import sys
from dataclasses import dataclass, field
from typing import Any

LEDGER_KEY_ENV = "SWARM_RESEARCH_LEDGER_KEY"

DISPOSITIONS = {"ACCEPTED", "REFUTED", "WITHDRAWN", "NOT_ESTABLISHED"}
# Core fields that are ALWAYS required
REQUIRED = (
    "id",
    "detected_utc",
    "detect_evidence",
    "findings",
    "repair_cites",
)
# Research-cycle fields; required when a research cycle is claimed
# (research_occurred unset or truthy), forbidden when it did not occur.
RESEARCH_FIELDS = (
    "researcher_session",
    "research_started_utc",
    "research_completed_utc",
)
# Conditional fields required when repair has been executed
REQUIRED_WHEN_REPAIR = (
    "researcher_session",
    "research_started_utc",
    "research_completed_utc",
    "repair_executed",
    "reviewer_id",
    "reviewer_verdict",
    "evidence_location",
)


@dataclass
class Finding:
    id: str
    disposition: str
    reproduction_evidence: str


@dataclass
class Record:
    id: str
    detected_utc: str
    detect_evidence: str
    researcher_session: str | None
    research_started_utc: str | None
    research_completed_utc: str | None
    findings: list[Finding] = field(default_factory=list)
    repair_authorized: bool = False
    repair_executed: str | None = None
    repair_cites: list[str] = field(default_factory=list)
    tests: list[str] = field(default_factory=list)
    reviewer_id: str | None = None
    reviewer_verdict: str | None = None
    evidence_location: str | None = None


def _parse_ts(value: Any):
    """Parse an ISO-8601 timestamp; return None when unparseable."""
    from datetime import datetime

    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except Exception:
        return None


def validate_record(raw: dict[str, Any]) -> list[str]:
    """Return a list of violations. Empty list == compliant.

    Two record shapes are valid (RT-H1, 2026-11-29):

    * ``research_occurred`` unset (legacy) or truthy — a research cycle is
      claimed: research fields are required, findings must be a non-empty list,
      and the repair invariants below apply.
    * ``research_occurred: false`` — the honest warn-only record: research
      fields must be absent or null, findings and repair_cites must be empty.
      No research cycle may be fabricated for a repair that never delegated one.

    Invariants enforced (true shape):
      * required fields present and non-empty;
      * every finding has a known disposition AND reproduction evidence;
      * a repair is non-compliant without a Researcher session;
      * research must start strictly before the repair executes;
      * a repair must cite the researcher session and at least one finding;
      * out-of-process repairs must be declared in repair_cites.
    """
    errors: list[str] = []
    research_occurred = raw.get("research_occurred", True)  # legacy records default to true

    if research_occurred is False:
        # False shape: honest no-research record (RT-H1).
        for key in ("id", "detected_utc", "detect_evidence"):
            if key not in raw or raw.get(key) in (None, "", []):
                errors.append(f"missing/empty required field: {key}")
        for key in RESEARCH_FIELDS:
            if raw.get(key) not in (None, ""):
                errors.append(f"{key} must be absent/null when research_occurred=false")
        if raw.get("findings") not in (None, [], ""):
            errors.append("findings must be empty when research_occurred=false")
        if raw.get("repair_cites") not in (None, [], ""):
            errors.append("repair_cites must be empty when research_occurred=false")
        if raw.get("repair_executed"):
            errors.append("repair executed without a researcher_session (out of process)")
        return errors

    if not isinstance(research_occurred, bool):
        errors.append("research_occurred must be a boolean")

    # True shape: a research cycle is claimed, so it must be fully recorded.
    for key in REQUIRED:
        if key not in raw or raw.get(key) in (None, "", [], {}):
            errors.append(f"missing/empty required field: {key}")

    for key in RESEARCH_FIELDS:
        if key not in raw or raw.get(key) in (None, ""):
            errors.append(f"missing/empty required field (research occurred): {key}")

    # Conditionally required fields when repair has been executed
    repair = raw.get("repair_executed")
    if repair:
        for key in REQUIRED_WHEN_REPAIR:
            if key not in raw or raw.get(key) in (None, "", [], {}):
                errors.append(f"missing/empty required field (repair executed): {key}")

    findings = raw.get("findings") or []
    if not isinstance(findings, list) or not findings:
        errors.append("findings must be a non-empty list")
    else:
        for i, f in enumerate(findings):
            if not isinstance(f, dict):
                errors.append(f"finding[{i}] is not an object")
                continue
            if f.get("disposition") not in DISPOSITIONS:
                errors.append(f"finding[{i}] disposition invalid: {f.get('disposition')!r}")
            if not str(f.get("reproduction_evidence") or "").strip():
                errors.append(f"finding[{i}] lacks reproduction_evidence")

    repair = raw.get("repair_executed")
    if repair:
        if not raw.get("researcher_session"):
            errors.append("repair executed without a researcher_session (out of process)")
        started = _parse_ts(raw.get("research_started_utc"))
        done = _parse_ts(repair)
        if started is None:
            errors.append("research_started_utc missing or not ISO-8601")
        elif done is None:
            errors.append("repair_executed is not ISO-8601")
        elif started >= done:
            errors.append("research_started_utc must precede repair_executed")
        cites = raw.get("repair_cites") or []
        if raw.get("researcher_session") and raw["researcher_session"] not in cites:
            errors.append("repair_cites must cite the researcher_session")
        if not any(str(c).startswith("finding:") or c in DISPOSITIONS for c in cites):
            errors.append("repair_cites must cite at least one finding disposition")
        if "out_of_process" in cites and not raw.get("repair_authorized"):
            errors.append("out-of-process repair must record repair_authorized=true")
    return errors


def load_ledger(path: str, hmac_key: bytes | None = None) -> list[dict[str, Any]]:
    """Read a researcher-first JSONL ledger into dicts.

    Integrity (RT round 10): when a key is available — the explicit
    ``hmac_key`` argument, else the ``SWARM_RESEARCH_LEDGER_KEY`` environment
    variable — every non-header line must carry the keyed per-line HMAC suffix
    ``json|hmac_hex`` written by ``researcher_first_enforcer``; a missing,
    malformed, or mismatched MAC is REJECTED with ``ValueError`` (a
    direct-write forged line without the key cannot validate). ``#`` header
    lines (e.g. the documented unkeyed-state note) are skipped. When no key is
    configured the ledger is read as plain JSONL exactly as before.
    """
    if hmac_key is None:
        value = os.environ.get(LEDGER_KEY_ENV)
        hmac_key = value.encode("utf-8") if value else None
    out = []
    with open(path, "r", encoding="utf-8") as fh:
        for n, line in enumerate(fh, 1):
            line = line.strip()
            if not line:
                continue
            if line.startswith("#"):
                continue  # documented header note
            if hmac_key is not None:
                sep = line.rfind("|")
                if sep < 0 or len(line) - sep - 1 != 64:
                    raise ValueError(
                        f"line {n}: missing/invalid per-line HMAC (tampered or "
                        "written without SWARM_RESEARCH_LEDGER_KEY)"
                    )
                payload, mac = line[:sep], line[sep + 1 :]
                expected = hmac.new(
                    hmac_key, payload.encode("utf-8"), hashlib.sha256
                ).hexdigest()
                if not hmac.compare_digest(expected, mac):
                    raise ValueError(f"line {n}: per-line HMAC mismatch (tampered)")
                line = payload
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"line {n}: invalid JSON: {exc}") from exc
    return out


# ---------------------------------------------------------------- Level 3
def detect_missing_research(
    sessions: list[dict[str, Any]],
    repair_session: str,
    *,
    min_output_tokens: int = 500,
) -> tuple[bool, list[str]]:
    """Return (compliant, reasons) using session evidence.

    `sessions` are dicts shaped like OpenCode `session_v2` rows:
    {id, parent_id, agent, time_created, time_idle, idle_outcome, tokens_output}

    A repair session is compliant only if there is an EARLIER Researcher session that
    completed successfully and produced more than `min_output_tokens`, and that session
    is *related* to the repair:

    * a CHILD of the repair session (``parent_id == repair.id``) - this is the flow
      AGENTS.md 3.7.6 describes, where the orchestrator delegates a researcher and then
      performs the repair itself; or
    * a SIBLING (``parent_id == repair.parent_id``) - when a separate repairer session
      is spawned alongside the researcher.

    Accepting both is deliberate: requiring the sibling shape alone rejected the
    documented orchestrator-repairs flow.
    """
    reasons: list[str] = []
    by_id = {s.get("id"): s for s in sessions}
    repair = by_id.get(repair_session)
    if repair is None:
        return False, [f"repair session {repair_session!r} not found in session evidence"]
    repair_id = repair.get("id")
    parent = repair.get("parent_id")
    # F7 (2026-11-20): a missing parent_id must FAIL CLOSED. The previous code appended
    # a reason and then compared `parent_id == None`, which matched every top-level
    # session - so a top-level repair could be reported compliant. Excluding falsy
    # values from the allowed set removes that fail-open path.
    allowed_parents = {p for p in (repair_id, parent) if p}
    if not parent:
        reasons.append("repair session has no parent_id; only a child Researcher can qualify")
    started = repair.get("time_created") or 0

    candidates = [
        s
        for s in sessions
        if s.get("agent") == "researcher"
        and s.get("parent_id") in allowed_parents
        and (s.get("time_idle") or 0) > 0
        and (s.get("time_idle") or 0) <= started
        and str(s.get("idle_outcome") or "") == "succeeded"
    ]
    if not candidates:
        reasons.append(
            "no completed Researcher session related to the repair (child or sibling) "
            "before the repair"
        )
        return False, reasons

    substantive = [s for s in candidates if int(s.get("tokens_output") or 0) >= min_output_tokens]
    if not substantive:
        reasons.append(
            f"Researcher session(s) exist but none produced >= {min_output_tokens} output tokens"
        )
        return False, reasons

    reasons.append(
        "earlier completed Researcher session found: "
        + ", ".join(str(s.get("id"))[:12] for s in substantive[:3])
    )
    return True, reasons


def _cli(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Researcher-first validator/detector")
    ap.add_argument("--validate", metavar="LEDGER.jsonl")
    ap.add_argument("--db", metavar="opencode.db")
    ap.add_argument("--repair-session")
    ap.add_argument("--min-output-tokens", type=int, default=500)
    args = ap.parse_args(argv)

    if args.validate:
        records = load_ledger(args.validate)
        bad = 0
        for rec in records:
            errs = validate_record(rec)
            if errs:
                bad += 1
                print(f"FAIL {rec.get('id')}: " + "; ".join(errs), file=sys.stderr)
            else:
                print(f"OK   {rec.get('id')}")
        return 1 if bad else 0

    if args.db and args.repair_session:
        import sqlite3

        # F9 (2026-11-20): do NOT use `immutable=1`. SQLite documents that it skips all
        # file locking and change detection. On this host it returns stale rows and an
        # incomplete WAL-only view; SQLITE_CORRUPT is a SQLite-documented risk, not a
        # host measurement. Plain read-only mode is correct.
        con = sqlite3.connect(f"file:{args.db}?mode=ro", uri=True)
        con.row_factory = sqlite3.Row
        rows = [
            dict(r)
            for r in con.execute(
                "select id, parent_id, agent, time_created, time_idle, idle_outcome, tokens_output from session_v2"
            )
        ]
        ok, reasons = detect_missing_research(
            rows, args.repair_session, min_output_tokens=args.min_output_tokens
        )
        for r in reasons:
            print(("OK   " if ok else "FAIL ") + r)
        return 0 if ok else 1

    ap.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(_cli())
