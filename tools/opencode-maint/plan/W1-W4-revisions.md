# W1–W4 Plan — Revisions accepted from the independent closeout review

Date: 2026-11-19. Status: PLANNING ONLY. Supplements `W1-W4-remediation-plan.md`.
Each item below was reproduced by the orchestrator before acceptance.

## R1 — W1 self-contradiction and fail-closed generation

- Detect the anchor **block** (line matching `- action:` followed by a `resource:` line containing
  the literal), then take the block end as the next line starting `- action:` or a top-level key.
- `insert_at` = that block end. This replaces both the `idx+3` and the `n+3` wording.
- If no valid block end exists (e.g. unterminated final block), the generator **aborts and writes
  nothing**. Post-conditions run at **generation** time, not only at apply time.
- No `min(len(lines), ...)` fallback may emit bytes for a malformed block.

## R2 — W2 undefined crash points closed

(a) Between manifest replace and `STATE=COMMITTED`: if STATE is `APPLYING` but the manifest already
matches the run's `after` hashes for every target, set `COMMITTED` and do **not** roll back.
(b) Crash during PREPARE: write `run.json` (targets + expected before/after) **before** any backup;
set `STATE=PREPARED` only after all backups and `SHA256SUMS` exist. A run dir without `STATE` is an
incomplete prepare: recovery removes the run dir (no target was touched).
(c) Resume after all files restored but before the manifest write: if every target == `before` and
the manifest still holds `after`, complete the manifest write and set `ROLLED_BACK` (restore no-op).

## R3 — W2 files created by a run

- Record `before: null` for targets that did not exist.
- Rollback **deletes** those targets and verifies absence.
- Rollback refuses unless `manifest.last_run_id == run_id` (prevents reverting a newer apply).

## R4 — Integrity anchor reality

- `manifest.sha256` must exist; `--check` must compare it; `--apply` and `--rebaseline` must rewrite
  it atomically.
- Detection power depends on `tools/opencode-maint/**` being tracked. It is currently untracked, so
  the anchor is **advisory** today. State this; it is `REQUIRES AUTHORIZATION` to change.

## R5 — W3 survivors

- Add a **total wall-clock deadline** in addition to the socket idle timeout (a trickling server
  resets idle timers indefinitely).
- Oversized response ⇒ `body_prefix: null` (never a partial prefix).
- Redaction cannot cover a credential embedded in a benign value (`{"message":"token=..."}`).
  Disclose this residual explicitly rather than claiming full coverage.
- Extend the runner exit legend with `-1`.
- HTTP 401 completes with `exit: 0` but must set `http_status: 401` and `auth_mode: "token"` so it
  cannot be mistaken for success.

## R6 — Maturity correction

- Level 4 **is** reachable in-repo through an OpenCode plugin; it is blocked only by
  `.opencode/opencode.json` `plugin.use * deny` (an owner decision), not by an external limit.
- The ledger path `.opencode/evidence/` is writable only by the evidence-recorder identity. Either
  restrict ledger writes to that identity or place the ledger under an orchestrator-writable path
  (e.g. `tools/opencode-maint/ledger/`).

## R7 — Remaining plan omissions

- Stale-lock liveness must not use `os.kill(pid, 0)` on Windows (it calls TerminateProcess). Use
  `OpenProcess(SYNCHRONIZE)` or `tasklist /FI "PID eq N"` plus the recorded process start time.
- A target with **no manifest entry** must be REFUSED, not skipped (`apply.py:188,225` currently
  skip when `meta` is falsy).
- The prose fix must also correct `runner.mjs:4-7` ("targeting ONLY the hardcoded OAEP remediation
  repository") and `:9` ("Operations (7)").

## Disposition

All seven reviewer findings: **ACCEPTED** (each reproduced). No reviewer finding was refuted.
