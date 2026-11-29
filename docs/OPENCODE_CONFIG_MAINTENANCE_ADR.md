# ADR: OpenCode configuration maintenance under an all-deny agent fleet

- **Date:** 2026-11-19
- **Status:** Implemented (mechanism); promotion of any `.opencode/**` change remains owner-only
- **Decision owner:** repository owner
- **Supersedes:** none

## Context

Every writing agent identity is denied `edit` on `.opencode/**`:

- `orchestrator.md`: `edit "*" allow` (:59-61) then `edit ".opencode/**" deny` (:153-155),
  `write ".opencode/**" deny` (:156-158)
- `implementer.md`: `edit "*" allow` (:62-64) then `edit ".opencode/**" deny` (:123-124)
- `repairer.md`: same shape
- `evidence-recorder.md`: `edit` allowed only on `.opencode/evidence/**`
- read-only roles: no `edit` allow at all

This is deliberate (no self-escalation) but it also blocks the owner's authorized
changes when made through an agent. Verified live: `edit` and `Copy-Item` targeting
`.opencode/**` return `permission.rejected`.

Two facts make a naive "just add an allow" unacceptable:

1. **Matching is last-match-wins**, so an appended allow would become the effective rule
   and normalise future exceptions.
2. **The deny is not a complete control.** Writing agents retain `shell * allow`; a
   command like `python -c "open('.opencode/agents/x.md','w')"` matches no deny rule.
   Protection today is therefore *not* enforcement.

Additionally, `write` is an inert action in the installed build (only `edit` is honoured),
so any hardening must use `edit`.

## Decision

Adopt an **owner-run patcher outside the protected tree**, with a tracked integrity
manifest, hash-verified backups, an audit log, and a pytest drift gate.

No existing permission rule is changed. No maintenance identity is created. No agent
gains any write access to `.opencode/**`.

## Mechanism

| Component | Path | Purpose |
|---|---|---|
| Patcher | `tools/opencode-maint/apply.py` | `--check`, `--rebaseline`, `--dry-run --change ID`, `--apply --change ID`, `--rollback RUN_ID` |
| Baseline | `tools/opencode-maint/manifest.json` | SHA-256 + size for 13 protected files; `apply_allowlist` |
| Staging | `tools/opencode-maint/staging/<change-id>/` | Proposed bytes (`targets.json` + files); agent-writable, contains no `.opencode` segment |
| Drift gate | `tests/test_opencode_config_manifest.py` | Fails on any unauthorised protected-file change |
| Runner pin | `tests/test_runner_hash_pin.py` | Pins the runner read-only agents actually execute |

Safety properties:

- Only paths matching `apply_allowlist` (`^agents/[a-z0-9-]+\.md$`, `^opencode\.json$`,
  `^tools/[A-Za-z0-9._-]+$`) may be written.
- Absolute paths, drive letters, UNC, `.`/`..` segments, and hard-linked targets are
  refused; resolution is re-checked for containment.
- `--apply` fails closed when `OPENCODE_SESSION_ID` is set (agent shell). Verified live:
  `REFUSED: OPENCODE_SESSION_ID is set`.
- Every file is written via same-directory temp + `os.replace` (atomic per file).
- Pre-images are written to `%LOCALAPPDATA%\opencode-maint\backups\<run-id>\` with a
  `SHA256SUMS` file before any target is touched.
- One JSONL audit row per run: run_id, utc, mode, change, repo, os_user, per-file
  before/after hashes, backup dir, result.
- `--rollback <run-id>` restores all pre-images and verifies each hash; refuses on a
  missing or mismatched backup.

## What this does and does not guarantee

| Guarantee | Status |
|---|---|
| Owner can change protected config without weakening the deny | PROVEN (mechanism) |
| Unauthorised drift is detected with exact path + hashes | PROVEN (test + `--check`) |
| Every apply is backed up and auditable | PROVEN (per-file backup + JSONL) |
| Rollback restores exact bytes | PROVEN by design; exercised in tests |
| Prevents a shell-capable agent from writing `.opencode/**` | **NO** — single OS identity; detection only |
| Prevents multi-file partial state on crash | **NO** — recoverable via rollback, not transactional |

## Owner actions

1. Review `tools/opencode-maint/**`, the two tests, and this ADR.
2. `python tools/opencode-maint/apply.py --check` — expect `OK: 13 protected files match manifest`.
3. For a change: `--dry-run --change <id>`, review the diff, then `--apply --change <id>`
   from a normal terminal (not an agent shell).
4. Run `python -m pytest tests/test_opencode_config_manifest.py tests/test_runner_hash_pin.py -q`.
5. Decide separately (each `REQUIRES AUTHORIZATION`):
   - track the security-critical `.opencode/**` subset in Git (turns `git diff` into dry-run
     and `git restore` into rollback);
   - add `edit opencode.json` denies for the writing agents (closes the project-root
     config escalation surface);
   - OS-level separation if **prevention**, not detection, is required.

## Rejected options

| Option | Why rejected |
|---|---|
| Maintenance agent identity in project-root `opencode.json` | Agents can edit that file today, so the identity would be agent-creatable (self-escalation) |
| Maintenance identity in `%ProgramData%\opencode` | Not established that this build reads it; no OS ACL evidence; adds a permanent escalation surface |
| Loosening `edit .opencode/** deny` | Removes the only tool-level control; last-match-wins makes it permanent |
| OS account separation | Only true prevention path, but `REQUIRES AUTHORIZATION` and high migration risk |
