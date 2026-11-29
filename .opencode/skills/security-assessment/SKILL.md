---
name: Security assessment
description: How to tell real enforcement from prompt text, and enumerate bypasses before claiming a control exists
---

## Classify every control by where it lives

| Layer | Enforced by | Strength |
|---|---|---|
| prompt / instruction text | the model choosing to comply | **none** — not a control |
| application config | permission rules, allowlists, sandbox flags | real only if the loader applies it |
| code | validation, authz check, path canonicalisation | real if every entry point calls it |
| OS / runtime | file ACLs, user identity, container boundary | strongest |

A rule that exists only in a prompt is not a control: it cannot be `PROVEN`, and
it is `GOVERNANCE GAP` only when no rule exists at any layer. Say which layer, if
any, actually enforces the behaviour.

## Bypass enumeration

For each control, try to name a path around it before declaring it sound:

1. **Alternate API** — same capability through a different function (`Set-Content` → `[IO.File]::WriteAllText`, `rm` → `shutil.rmtree`).
2. **Alternate encoding** — URL-encode, base64, UTF-16, homoglyph, null byte, case variation, whitespace.
3. **Path escape** — `..`, absolute path, `~`, symlink, junction, `\\?\` prefix, trailing dot/space (Windows).
4. **Argument injection** — unquoted interpolation into a shell, `--` terminator, leading `-`.
5. **Glob expansion** — a pattern that matches more than intended, or expands differently in PowerShell than in bash.
6. **Environment override** — an env var that changes the root, the config path, or the trust anchor.
7. **Ordering** — check performed before a later mutation, TOCTOU window, check on the wrong object.
8. **Error path** — exception skips the check; missing dependency defaults to allow.

## Labels

- `PROVEN` — you observed the denial or behaviour **at runtime**.
- `SUPPORTED` — you read the enforcing code path and its callers, but did not
  execute it. Reading code is never `PROVEN`.
- `INFERRED` — config or a declaration states it; the enforcing code was not read.
- `NOT ESTABLISHED` — neither observed nor established from config or code.
- `GOVERNANCE GAP` — the expected control does not exist at any layer, prompt
  text included.

## Rules

- Fail **closed**. An unreachable verifier is a denial, not a pass.
- Cite `file:line` for every code control; paste the config block for every config control.
- Never print a secret. Report location and type only.
- Test a control by its cheapest bypass; do not exercise a live system to prove a point.
