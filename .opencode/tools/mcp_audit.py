#!/usr/bin/env python3
"""MCP audit + fail-closed check for this project.

Usage:
    python .opencode/tools/mcp_audit.py            # check + append audit record
    python .opencode/tools/mcp_audit.py --dry-run  # check only, no record

Exit codes:
    0  every connected MCP server is authorised
    1  at least one denied (or unknown) server is connected  -> FAIL CLOSED
    2  the running daemon could not be queried               -> FAIL CLOSED
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone

PROJECT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG = os.path.join(PROJECT, "opencode.json")
GLOBAL_CONFIG = os.path.join(
    os.path.expanduser("~"), ".config", "opencode", "opencode.json"
)
STATE_DIR = os.path.join(os.path.expanduser("~"), ".local", "state", "v-horseshoe")
AUDIT = os.path.join(STATE_DIR, "mcp-audit.jsonl")

# Servers this project permits. Everything else must be denied by policy.
ALLOWED = {"local-models"}
REQUIRED = {"local-models"}  # absence means the daemon reported no state -> fail closed


def _load(path):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def denied_servers():
    cfg = _load(CONFIG)
    out = set()
    for rule in cfg.get("policies") or []:
        if (
            isinstance(rule, dict)
            and rule.get("action") == "mcp.use"
            and rule.get("effect") == "deny"
        ):
            out.add(rule.get("resource"))
    return out


def policy_digest():
    """Stable digest of the effective deny posture (catalog integrity anchor)."""
    cfg = _load(CONFIG)
    payload = {
        "policies": cfg.get("policies") or [],
        "agents": cfg.get("agents") or {},
    }
    blob = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def connected_servers():
    """Query the local daemon for live MCP state. No external network."""
    try:
        res = subprocess.run(
            ["opencode", "api", "GET", "/api/mcp"],
            capture_output=True,
            text=True,
            timeout=60,
            shell=True,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return None, f"daemon query failed: {exc}"
    if res.returncode != 0:
        return None, f"daemon query exit={res.returncode}: {res.stderr.strip()[:200]}"
    try:
        doc = json.loads(res.stdout)
    except ValueError as exc:
        return None, f"unparseable daemon response: {exc}"
    names = set()
    for row in doc.get("data") or []:
        if isinstance(row, dict) and row.get("name"):
            status = row.get("status") or {}
            state = status.get("status") if isinstance(status, dict) else status
            if state in ("connected", "pending"):
                names.add(row["name"])
    return names, None


def _session_binding():
    """Best-effort session + agent attribution for the audit record.

    Prefers OPENCODE_SESSION; otherwise the most recent session recorded for this
    project directory in the local store. Read-only; never raises.
    """
    sid = os.environ.get("OPENCODE_SESSION") or None
    agent = None
    db = os.path.join(os.path.expanduser("~"), ".local", "share", "opencode", "opencode.db")
    try:
        import sqlite3

        con = sqlite3.connect("file:" + db + "?mode=ro", uri=True)
        try:
            if sid:
                row = con.execute("SELECT agent FROM session_v2 WHERE id=?", (sid,)).fetchone()
                agent = row[0] if row else None
            else:
                row = con.execute(
                    "SELECT id, agent FROM session_v2 WHERE directory=? ORDER BY time_updated DESC LIMIT 1",
                    (PROJECT,),
                ).fetchone()
                if row:
                    sid, agent = row[0], row[1]
        finally:
            con.close()
    except Exception:
        pass
    return sid, agent


def main(argv):
    dry = "--dry-run" in argv
    digest = policy_digest()
    denied = denied_servers()
    live, err = connected_servers()
    _sb = _session_binding()

    record = {
        "at": datetime.now(timezone.utc).isoformat(),
        "policy_sha256": digest,
        "denied": sorted(d for d in denied if d),
        "allowed": sorted(ALLOWED),
        "live": None if live is None else sorted(live),
        "error": err,
        "session": _sb[0],
        "agent": _sb[1],
    }

    if live is None:
        print("FAIL-CLOSED: " + str(err))
        return 2

    missing_required = sorted(REQUIRED - live)
    if missing_required:
        print("FAIL-CLOSED: daemon did not report required server(s): " + str(missing_required))
        return 2

    unauthorised = sorted(live - ALLOWED)
    record["unauthorised"] = unauthorised
    record["ok"] = not unauthorised

    print(f"policy_sha256 : {digest}")
    print(f"denied        : {sorted(d for d in denied if d)}")
    print(f"live          : {sorted(live)}")
    print(f"unauthorised  : {unauthorised or 'none'}")

    missing_denies = sorted(s for s in live - ALLOWED if s not in denied)
    if missing_denies:
        print(f"POLICY GAP   : live but not denied by policy: {missing_denies}")

    if not dry:
        os.makedirs(os.path.dirname(AUDIT), exist_ok=True)
        with open(AUDIT, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, sort_keys=True) + "\n")
        print(f"audit         : appended to {AUDIT}")

    if unauthorised:
        print("RESULT        : FAIL-CLOSED - unauthorised MCP server connected")
        return 1
    print("RESULT        : OK - only authorised servers connected")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
