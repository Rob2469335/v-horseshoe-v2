---
description: Permission, bypass and secret review of a subsystem or change
agent: security-reviewer
---

Audit `$ARGUMENTS` for real enforcement. Read-only: no edits, no exploitation of live systems.

## Steps

1. Enumerate the assets: secrets, credentials, mutable state, destructive operations, network egress, filesystem roots.
2. For each control, classify **where** it lives:
   - **prompt/instruction text** — not a control;
   - **application config** (agent permissions, allowlists, deny lists, sandbox settings);
   - **code** (validation, path checks, authz checks);
   - **OS/runtime** (file permissions, user identity, container boundary).
3. For each control, try to name a bypass: alternate API, alternate encoding, path escape (`..`, absolute path, symlink, `~`), argument injection, glob expansion, environment variable override, default fallback, error path that skips the check.
4. Distinguish `PROVEN` (the denial or behaviour was observed at runtime) from `SUPPORTED` (you read the enforcing code path and its callers, but did not execute it) from `INFERRED` (config or a declaration states it) from `NOT ESTABLISHED`.
5. Check secrets handling: no secrets in logs, evidence files, commit content, or error messages. Never print a secret value in the report — cite its location and type only.
6. Check that a failing check fails **closed**, not open.

## Output format

- **Scope** — what was audited.
- **Controls** — table: control, where enforced (prompt/config/code/OS), bypass found, label.
- **Findings** — severity, `file:line`, the issue, the concrete attack path, the smallest fix.
- **Secrets** — location/type only, or `NONE OBSERVED`.
- **Not verified** — explicit list.
- **`BLOCKING: <n>`** — final line.
