---
name: Deep investigation
description: How to investigate an unfamiliar codebase or subsystem before proposing changes
---

## Order

1. **Map** — `glob` the top level, read the project map (`AGENTS.md`, `docs/ARCHITECTURE.md`), then only the subtree the question touches.
2. **Locate** — `grep` for the exact symbol, config key or error string. Prefer `path:line` hits over prose.
3. **Read the real code** — open the function and its callers. Do not infer behaviour from a name or a docstring.
4. **Check authority** — if a document claims a rule, find the code that enforces it. Prose is not enforcement.
5. **Check history only if it changes the answer** — you have no shell, so do not attempt one. Report the history request (`git log -S <symbol>`, `git blame`) as `BLOCKED` and hand it back to the orchestrator.

## Evidence rules

- Every claim gets `path:line` or a command output.
- Separate observation from inference; mark unknowns `NOT ESTABLISHED`.
- If two sources disagree, cite both and say which is authoritative and why.
- Do not read secrets, `.env`, auth stores or session databases.

## Stop

Stop when the question is answered, not when the repository is exhausted.
