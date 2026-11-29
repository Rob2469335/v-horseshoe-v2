# http-get-v1 — Corrected W1–W4 Remediation Plan (NOT IMPLEMENTED)

Status: PLANNING ONLY. `--apply http-get-v1` is PROHIBITED. Nothing in this document is implemented.
Date: 2026-11-19. Authority: owner mission "Watchdog Verification, Independent Review Closeout,
and HTTP Capability Remediation Readiness". Supersedes nothing; supplements the preserved audit
(`audit/2026-11-19-http-get-v1-verdict.md`).

---

## W1 — Generator correctness (F-01, F-10)

**Defect (PROVEN).** `stage_http_get.py:219-227`: `idx` is the `resource:` line, so the block is
`action=idx-1, resource=idx, effect=idx+1` and the first index after it is `idx+2`. `idx+3` inserts
after the *next* rule's `- action:`, producing an orphan `{action}` item and duplicate `resource`
keys — the new grant is lost and the adjacent rule is structurally damaged.

**Safe insertion algorithm**
1. Find the anchor rule by scanning for a *block* (`- action:` at n, `resource:` at n+1, `effect:`
   at n+2), not by matching a lone `resource:` line.
2. Require the anchor block's `resource` to contain the expected literal.
3. `insert_at = n + 3` (index after the matched block) — equivalent to the corrected arithmetic.
4. Bounds-check `n+2 < len(lines)` **before** indexing; never index `idx+1` unguarded.
5. Refuse to guess: if the target region is not a well-formed 3-key block, **ABORT the whole
   change** (non-zero exit, no files written). Do not skip and continue.
6. Do **not** require `effect:` to be the immediately-following line when extra keys are present;
   detect the block end as "next line that starts a new `- action:` or is a top-level key",
   rather than assuming a 3-line shape.

**Post-conditions (must all hold or the staged change is rejected)**
- Every staged agent file parses with a real YAML parser; frontmatter yields a list.
- Rule count == source rule count + 1.
- Every rule is a mapping containing exactly/at least `action`, `resource`, `effect`.
- Exactly one rule per file contains the `http-get` resource and `effect: allow`.
- No duplicate keys in any rule (check by parsing with a duplicate-key-rejecting loader).

**Prose consistency (all five files)**
`researcher.md:231` still says "five read-only operations"; `tester.md` says "seven". Each of
researcher, architect, reviewer, security-reviewer, tester must enumerate the ops actually granted
to that role and mention `http-get` (method GET only, exact allowlist, 2048-byte body prefix).
`runner.mjs:9-16` header must say 8 operations.

---

## W2 — Transaction and recovery safety (F-02, F-03, F-07, F-08)

**Defect (PROVEN).** Backup and `os.replace` are interleaved (`apply.py:234-243`); `SHA256SUMS` is
written after the loop (`:244`); rollback verifies per-file then restores (`:279-296`); `cmd_rebaseline`
writes the manifest non-atomically (`:155`); the `--apply` guard is `OPENCODE_SESSION_ID` only (`:220`)
and an empty string bypasses it; `--rebaseline` has no guard.

**Explicit transaction states** (persisted in the run directory as `STATE`):
`PREPARED` → `APPLYING` → `COMMITTED`; failure paths `ROLLBACK_REQUIRED`, `ROLLED_BACK`,
`RECOVERY_REQUIRED`.

**Phase 1 — PREPARE (no target touched)**
1. Read and validate all staged bytes (W1 post-conditions).
2. Verify every target's current hash equals the manifest `before`.
3. Write every pre-image + `SHA256SUMS` + `STATE=PREPARED`; fsync; only then continue.

**Phase 2 — APPLY**
4. Set `STATE=APPLYING`.
5. For each target: temp file in same directory → `os.replace`.
6. On any failure: leave `STATE=ROLLBACK_REQUIRED`, stop, report; do not continue partially.

**Phase 3 — COMMIT**
7. Atomically update manifest (temp + `os.replace`).
8. Append audit row.
9. Set `STATE=COMMITTED`.

**Crash matrix (what recovery must do)**
| Crash point | On-disk state | Recovery action |
|---|---|---|
| Before first replace | targets=before, STATE=PREPARED | `--rollback` = no-op; state→ROLLED_BACK |
| Between replaces | mixed before/after, STATE=APPLYING | per-file: if `target==after` restore from backup; if `target==before` no-op; else RECOVERY_REQUIRED |
| After last replace, before manifest | targets=after, manifest=before, STATE=APPLYING | same per-file rule; all files are `after` so restore all |
| During rollback | mixed, STATE=ROLLBACK_REQUIRED | resume: verify remaining backups, continue; already-restored files are no-ops |
| During manifest replace | temp file present | ignore temp; manifest is either old or new (atomic) → RECOVERY_REQUIRED if ambiguous |

**Rules**
- Rollback pass 1: verify **all** backups and classify **all** targets (before/after/other). Any
  "other" ⇒ RECOVERY_REQUIRED, zero mutations.
- Rollback pass 2: restore only files whose target == after; treat target == before as no-op.
- Re-hash each restored file independently after write.
- Manifest written atomically in both apply and rollback.
- `--rebaseline`: atomic write **and** a backup of the previous manifest; guarded against agent
  shells (same guard as `--apply`, using `is not None` semantics).
- Stale lock: record PID + start time; on acquire, if the PID is not alive, replace the lock.
- Guard fix: `if os.environ.get("OPENCODE_SESSION_ID") is not None:` (empty string blocks).

**Integrity anchor (F-08)** — must NOT be self-referential:
- `tools/opencode-maint/manifest.sha256` stores the manifest's hash, **outside** the manifest.
- A test asserts `sha256(manifest.json) == manifest.sha256` and that `manifest.sha256` is not
  derived from `manifest.json` at runtime.
- Protection assumption stated honestly: an agent with write access to `tools/` can forge both;
  the anchor makes drift *detectable against the tracked repository*, not unforgeable.

---

## W3 — HTTP safety and redaction (F-05, F-06, F-11, F-12)

**Redaction (fixes the three escapes)**
1. **Redact before truncation**: parse the full body (bounded by the 1 MiB cap), redact, then slice
   to 2048 bytes. Never redact a pre-truncated string.
2. **Key normalisation**: lower-case, strip non-alphanumerics, then match substrings
   `password`, `passwd`, `pwd`, `secret`, `token`, `apikey`, `authorization`, `cookie`, `credential`,
   `jwt`, `sessionid`.
3. **Any value type**: strings, numbers, booleans, arrays, objects and null under a sensitive key
   are replaced with `"[REDACTED]"`.
4. **Malformed / non-JSON**: if the body does not parse, do not emit it at all — emit
   `body_prefix: null`, `body_sha256`, and `format: "non-json"`. Fail closed.
5. **Untrusted-content marking**: every payload carries `"body_prefix_is_untrusted_data": true`.

**Exit semantics (F-12)**
- Transport failure ⇒ payload `exit: -1`, `error: <code>`, `status: null`.
- Oversized body ⇒ `exit: 0`, `status`, `bytes: <counted>`, `truncated: true`, `body_sha256: null`.
- Only a completed response with HTTP status ⇒ `exit: 0`.

**F-06 authentication (GOVERNANCE GAP, not a solved item)**
- The runner sends only `Accept: application/json`; no credentials.
- `main.py:738-759` bypasses the token guard only for `/health`, `/readyz`, `/`, `/docs`,
  `/openapi.json`. Under token mode, `/status`, `/router`, `/critic`, `/tools`, `/timeline`,
  `/control/overview` return 401.
- Therefore the capability works **only** against an unauthenticated local backend.
- **Decision required (owner):** either (a) restrict the v1 allowlist to `/health` and `/readyz`
  (which work in both modes), or (b) authorize a credential-bearing variant with an explicit
  secret-handling design. Do not invent authentication; do not weaken the backend.

**F-11 information exposure assessment**
- Allowlisted responses are aggregate/metadata (model lists, counts, capability names, bucket
  counts, heal `detail`).
- Headers — including `Set-Cookie` — are never emitted.
- The 2048-byte prefix enters agent context; it must be labelled untrusted data (above) so it is
  never treated as instructions.
- Residual: `/control/overview` `detail` may carry absolute paths or exception text; classify as
  LOW and note it.

---

## W4 — Tests and integrity

1. **Staged-artifact YAML contract**: parse every `staging/<id>/*.md`; derive expected rule count
   from the source `.opencode/agents/*.md`; assert +1 and full 3-key structure; assert exactly one
   `http-get` allow. (This test fails on today's staged bytes — that is the point.)
2. **Crash injection at every boundary** in the W2 matrix; assert the resulting STATE and that
   recovery converges.
3. **Corrupted backup** ⇒ rollback refuses with zero mutations.
4. **Stale lock** (dead PID) ⇒ acquired; live PID ⇒ refused.
5. **Multi-file rollback** restores all files byte-exactly.
6. **Allowlist enumeration**: assert the exact port/path sets, not just one positive.
7. **Manifest integrity anchor**: `manifest.sha256` matches; editing the manifest alone fails.
8. **Atomic rebaseline**: crash mid-rebaseline leaves the previous manifest valid.
9. **Documentation consistency**: the prose ops list matches the granted rules per agent.
10. **Raw outputs preserved** for every test run.

---

## Researcher-first maturity (Workstream D)

| Level | Meaning | Current state |
|---|---|---|
| 1 Documented | AGENTS.md §3.7.6 | **ACHIEVED** (2026-11-19, 42-line insertion) |
| 2 Recorded | JSONL ledger | **NOT IMPLEMENTED** |
| 3 Detectable | tests flag missing/invalid records | **NOT IMPLEMENTED** |
| 4 Enforced | runtime gate blocks progression | **NOT ACHIEVABLE in-repo** |
| 5 Verified | independent tests prove enforcement | **NOT IMPLEMENTED** |

Ledger record (`.opencode/evidence/researcher-first.jsonl`), one per failure:
`id, detected_utc, detect_evidence, researcher_session, research_started_utc,
research_completed_utc, findings[{id, disposition, reproduction_evidence}],
repair_authorized, repair_executed, repair_cites, tests, reviewer_id, reviewer_verdict,
evidence_location`.

Invariants: `research_started_utc < repair_executed`; every disposition carries reproduction
evidence; a session id alone is not compliance; out-of-process repairs recorded explicitly;
missing evidence cannot become compliance by omission.

**Honest boundary**: levels 1–3 are enforceable inside this repo. Level 4 requires an external
runtime gate at the tool boundary (the orchestrator intercepting `edit`/`shell` when no valid
ledger row exists) — outside this repository's reach. Do not describe the current repo as
runtime-enforced.

---

## Outstanding owner decisions

1. F-06: restrict v1 to `/health` + `/readyz`, or authorize a credential-bearing variant.
2. Track `.opencode/**` and `tools/opencode-maint/**` in git (`REQUIRES AUTHORIZATION`).
3. Apply `http-get-v1` at all (`PROHIBITED` during this mission).
4. Authorize W1–W4 implementation (not granted).
5. Provider timeout configuration to reduce hang frequency (owner-applied).
