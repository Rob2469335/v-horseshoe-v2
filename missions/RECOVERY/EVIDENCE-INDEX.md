# Recovery Evidence Index — 2026-12-03

Status: **PARTIAL — preservation complete, restoration blocked, no recovery commit as of 2026-12-03T23:44:28Z.**
This file is the repository-side index for evidence held in the archive. Raw bulk is not committed.

## Repository

| Field | Value |
|---|---|
| Root | `<repo root>` |
| Branch | `agent/s8-build-policy-v2` |
| HEAD (unchanged) | `26a29e246bd7496c83f273aef56696e0aa63ec32` |
| Working tree | 670 porcelain entries at mission start; 539 porcelain entries after quarantine and before the Group 0 commit (untracked directories collapse, so 581 removed files reduced the entry count by ~138, not 581) |

## Mission documents

| File | Bytes | SHA-256 |
|---|---:|---|
| `2026-12-03-autonomous-repository-recovery.md` (v1) | 28,801 | `759f3c313b61deeb481ca52e72baeafb124909b877d7cebac5fe7dd97ed59450` |
| `2026-12-03-autonomous-repository-recovery-v2.md` | 33,732 | `88def8afdcc33e9ad7d9b19a6c5ebda09cc8aef230a8a0c0ea2da24b86ac462e` |

## Version precedence

`2026-12-03-autonomous-repository-recovery-v2.md` is **operative**. It was saved under a distinct name rather than the canonical path because it would otherwise overwrite v1; both are preserved unmodified; byte-equality to the owner's source remains NOT ESTABLISHED (see Not established). v2 adds mandatory fleet/panel participation that v1 lacks.

## Archive

Destination: `..\_oaep-archive\2026-12-03\`

- Archived baseline files verified: **4,041 / 4,041** — the dirty set captured before the mission wrote its own documents.
- A later re-count found **4,042**; the single delta is `missions/RECOVERY/2026-12-03-autonomous-repository-recovery.md` itself (28,801 B, written after the backup). Arithmetic closes exactly: 293,378,423 - 293,349,622 = 28,801. No baseline file is unaccounted for.
- Collisions: 0; mismatches: 0; missing source: 0
- Destination verified outside the Git worktree; no pre-existing content overwritten.
- Same physical volume: this is an organisational copy, **not** disaster-recovery redundancy.
- Protective `%TEMP%` backup retained and not modified.

## Quarantine

- 581 candidates archived, SHA-256 verified, then removed from the working tree.
- 15 tracked deletions (`tools/opencode-maint/**` and others) are pre-existing and unstaged; they are not part of Group 0 and still need a Group 2 disposition.
- Destination re-verification: **581 / 581** archive copies re-hashed against source hashes; see `manifests/quarantine-verification.json`.
- Blocked: 0 tracked, 0 changed-since-classification, 0 collisions, 0 copy mismatches.
- Held back by instruction: `v/` (2), `utf8` (1), `.rob/` (10), `oc_exec/` (10), `.opencode/_loop_probe/` (6).

## Security

- Gitleaks 8.30.1: 8,584 findings. The high-signal credential rules (AWS/GCP/GitHub OAuth/Telegram/private-key) fire only in gitignored `data/` or archive-only evidence. **12 `generic-api-key` hits are in commit-candidate trees and are NOT adjudicated**: `manifests/gitleaks-adjudication.csv` marks all 12 `PENDING_INDEPENDENT_REVIEW`, 8 as `REQUIRES_MANUAL_REVIEW`. Any commit touching those paths is gated on that review. Report SHA-256 `0DF0F0B2565FEB1B35961DA9AA8D0CF8E800791151DB38434EA2364A7000EB38`.
- Six filename-shaped files: **zero content findings**; per-finding adjudication is `manifests/gitleaks-adjudication.csv` (12 candidate-tree findings, 8 pending manual review).
- `classification`, `git_disposition` and `reason` columns are intentionally blank in `evidence-index.csv`; full disposition is Group 5 work, not Group 0.
- `%TEMP%` backup non-mutation is attested by its manifest, not by a post-copy re-hash.
- Blocking review findings (security findings, distinct from Experiment J F1/F2): F1 (token file DACL not protected; writer preserves loose ACL), F2 (credential store inside agent write root), F5 (tests mint live tokens into `data/`).
- Group 1 (`dependencies.py`) is **COUPLED**: no subset yields `verify_readonly_scope` without changing existing authorization behaviour. A temporary shim would be fail-open and is prohibited by the mission.

## Agent participation

| Role | Session |
|---|---|
| Inventory researcher | `ses_dc1d9b0b7ffdh6TXI4BJlWAEm3` |
| Loader-behaviour researcher | `ses_dc1d9b0b7ffe0BW6UQbqnFYYw2` |
| Security reviewer | `ses_dc1c3e934ffezI8SN8B65KRrpZ` |

Not executed: free-researcher catalogue refresh, local-Qwen first attempt, Go panel. Recorded `NOT ESTABLISHED`.

## Not established

- Byte-equality of the saved mission against the owner's source (hash provided for comparison).
- Remediation of F1/F2/F5; Group 1 commit; Groups 2–5.
- Runtime behaviour of the application (import-only evidence exists).
