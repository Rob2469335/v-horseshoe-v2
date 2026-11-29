---
name: Evidence reporting
description: How to record reproducible evidence for a completed task
---

## What to record

- Timestamp, objective, and the acceptance criteria as stated.
- Every command run, verbatim, with its exit code and relevant output.
- File hashes for changed files (`Get-FileHash` / `sha256sum`).
- `git rev-parse HEAD` and `git status --porcelain` summary.
- The verdict, with each claim tied to the evidence that proves it.

## Rules

- A claim without evidence is written as `NOT ESTABLISHED`, not as a conclusion.
- Distinguish `PROVEN` (observed now), `SUPPORTED` (consistent evidence), `INFERRED` (reasoned), `GOVERNANCE GAP` (missing control).
- Redact secrets: never record tokens, keys, passwords, `.env` contents, or session databases.
- One file per task: `.opencode/evidence/<date>-<slug>.md`.

## Test

Would a different agent, with only this file, be able to reproduce the result? If not, add the missing command.
