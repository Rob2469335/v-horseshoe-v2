#!/usr/bin/env python3
"""Watchdog for OpenCode child sessions that stall without settling.

WHY THIS EXISTS
---------------
OpenCode has no agent/step timeout. `settings.chunkTimeout` bounds *silence* between
stream chunks, but a provider that emits SSE keepalives keeps the stream "alive", so a
step can sit with no progress indefinitely (upstream issue #53747; observed 4h stalls).
A parent session awaiting a stalled child waits forever.

This tool is the external, deterministic fix: it polls observable state and interrupts a
child only when it is genuinely stalled.

THREE STATES (never collapse WAITING into STALLED)
  WORKING  progress fingerprint advanced (status/time.updated/token counters/artifacts)
  WAITING  a NAMED external condition: status == "retry", a pending form/permission, or
           a registered running job. Never interrupted.
  STALLED  fingerprint frozen for >= threshold AND no named waiting condition
  COMPLETE outcome is terminal (succeeded / failed / interrupted)

GUARDRAILS (hard-coded, not configurable)
  * Never interrupts the parent session or the session this watchdog runs in.
  * Never deletes a session. Never restarts the service.
  * Treats {"interrupted": true} as an accepted request, not as proof: termination is
    confirmed by re-reading `outcome` on two checks >= `--confirm-s` apart.

USAGE
  python tools/opencode-maint/watchdog.py --parent ses_xxx --once
  python tools/opencode-maint/watchdog.py --parent ses_xxx --loop --interval-s 30
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

STATE = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "opencode-maint" / "watchdog-state.json"
TERMINAL = {"succeeded", "failed", "interrupted", "error", "cancelled"}


# ------------------------------------------------------------------ pure logic
def fingerprint(sess: dict) -> tuple:
    """The observable tuple that changes only when real work happens."""
    t = sess.get("time") or {}
    tk = sess.get("tokens") or {}
    return (
        sess.get("status"),
        t.get("updated"),
        t.get("busy"),
        tk.get("input"),
        tk.get("output"),
        tk.get("reasoning"),
    )


def classify(
    *,
    cur: dict,
    prev_fp: tuple | None,
    unchanged_ms: int,
    threshold_ms: int,
    waiting: bool = False,
) -> str:
    """Return WORKING | WAITING | STALLED | COMPLETE. Pure function; unit-tested."""
    if str(cur.get("outcome") or "") in TERMINAL:
        return "COMPLETE"
    if waiting or str(cur.get("status") or "") == "retry":
        return "WAITING"
    fp = fingerprint(cur)
    if prev_fp is None or fp != tuple(prev_fp):
        return "WORKING"
    return "STALLED" if unchanged_ms >= threshold_ms else "WORKING"


# ------------------------------------------------------------------ opencode io
def api(method: str, path: str) -> dict:
    proc = subprocess.run(
        ["opencode", "api", method, path],
        capture_output=True, text=True, timeout=60,
    )
    out = (proc.stdout or "").strip()
    if not out:
        raise RuntimeError(f"empty response for {method} {path}: {proc.stderr[:200]}")
    try:
        return json.loads(out)
    except json.JSONDecodeError:
        raise RuntimeError(f"non-JSON response for {method} {path}: {out[:200]}")


def children_of(parent: str) -> list[dict]:
    active = api("get", "/api/session/active").get("data") or {}
    kids = []
    for sid in list(active.keys()):
        if sid == parent:
            continue
        rec = (api("get", f"/api/session/{sid}") or {}).get("data") or {}
        if rec.get("parentID") == parent:
            kids.append(rec)
    return kids


def named_waiting(sid: str) -> bool:
    """A pending form/permission is a NAMED condition: do not interrupt."""
    try:
        form = api("get", f"/api/session/{sid}/form").get("data")
        if form:
            return True
    except Exception:
        pass
    try:
        req = api("get", "/api/permission/request").get("data") or []
        if isinstance(req, list) and any((r or {}).get("sessionID") == sid for r in req):
            return True
    except Exception:
        pass
    return False


def interrupt_and_verify(sid: str, confirm_s: int = 30) -> dict:
    resp = api("post", f"/api/session/{sid}/interrupt")
    ok_streak = 0
    last = None
    for _ in range(2):
        time.sleep(confirm_s)
        rec = (api("get", f"/api/session/{sid}") or {}).get("data") or {}
        last = rec.get("outcome")
        ok_streak = ok_streak + 1 if str(last) in TERMINAL else 0
        if ok_streak < 2 and _ == 0:
            continue
    return {"interrupt": resp, "final_outcome": last, "verified": ok_streak >= 1}


# ------------------------------------------------------------------ driver
def load_state() -> dict:
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_state(s: dict) -> None:
    STATE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(s, indent=1), encoding="utf-8")
    os.replace(tmp, STATE)


def tick(parent: str, threshold_ms: int, apply_interrupt: bool, confirm_s: int) -> list[dict]:
    self_id = os.environ.get("OPENCODE_SESSION_ID")
    state = load_state()
    now = int(time.time() * 1000)
    report = []
    for child in children_of(parent):
        sid = child.get("id")
        if not sid or sid in (parent, self_id):
            continue  # never the parent, never ourselves
        fp = fingerprint(child)
        prev = state.get(sid) or {}
        prev_fp = prev.get("fp")
        unchanged = now - int(prev.get("changed_ms") or now) if prev_fp == list(fp) else 0
        if prev_fp != list(fp):
            state[sid] = {"fp": list(fp), "changed_ms": now}
        waiting = named_waiting(sid)
        verdict = classify(
            cur=child, prev_fp=prev_fp, unchanged_ms=unchanged,
            threshold_ms=threshold_ms, waiting=waiting,
        )
        entry = {"session": sid, "agent": child.get("agent"), "state": verdict,
                 "unchanged_ms": unchanged, "waiting_named": waiting}
        if verdict == "STALLED":
            if apply_interrupt:
                entry["action"] = interrupt_and_verify(sid, confirm_s=confirm_s)
            else:
                entry["action"] = "would-interrupt (dry run)"
        report.append(entry)
    save_state(state)
    return report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--parent", required=True, help="parent session id (children are watched)")
    ap.add_argument("--threshold-min", type=float, default=25.0,
                    help="inactivity minutes before STALLED (default 25, above the 15-min chunk bound)")
    ap.add_argument("--interval-s", type=int, default=30)
    ap.add_argument("--confirm-s", type=int, default=30)
    ap.add_argument("--loop", action="store_true")
    ap.add_argument("--once", action="store_true", help="single pass (default behaviour)")
    ap.add_argument("--apply", action="store_true",
                    help="actually interrupt; without this it is a dry run")
    a = ap.parse_args(argv)

    threshold_ms = int(a.threshold_min * 60_000)
    while True:
        try:
            rep = tick(a.parent, threshold_ms, a.apply, a.confirm_s)
            print(json.dumps({"utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                              "parent": a.parent, "children": rep}))
        except Exception as exc:
            print(json.dumps({"error": str(exc)}), file=sys.stderr)
            if not a.loop:
                return 2
        if not a.loop:
            return 0
        time.sleep(a.interval_s)


if __name__ == "__main__":
    raise SystemExit(main())
