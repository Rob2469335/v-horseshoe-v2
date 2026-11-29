---
name: Autonomous implementation
description: The end-to-end loop for an authorized change, from reproduction to recorded evidence
---

## Loop

1. **Reproduce.** Run the failing command or confirm the missing behaviour against the real code path. No patch from a description or a summary.
2. **Locate.** `grep` the symbol, read the function, its callers and its test. Name the authoritative path.
3. **Check authority.** Read `AGENTS.md` and the owning document. If the change is outside the stated scope, touches an authority file, a frozen contract, CI, dependencies, or an untracked file of unknown provenance → **stop and name the boundary**. Do not guess.
4. **Plan.** Smallest coherent change; enumerate alternatives only if a wrong choice would be expensive to undo. Reuse existing abstractions.
5. **Baseline.** `git status --short`, branch, relevant test subset, lint. Record pre-existing failures before you can be blamed for them.
6. **Implement** one logical change plus the test that fails without it.
7. **Test.** Targeted tests and lint only, for the files touched.
8. **Diagnose → repair → retest** until the acceptance criteria are met. Classify each failure: yours (fix), pre-existing (report), environment (report `BLOCKED`). Never weaken, skip or delete a test.
9. **Audit.** Re-read your own diff. Scope drift? Unrelated file? Assertion that cannot fail? Failure path unverified?
10. **Record.** Evidence file with verbatim commands, exit codes, hashes, and the verdict.

## Boundaries

| Class | Action |
|---|---|
| Ordinary implementation failure | fix, retest, continue |
| In-scope integration defect | repair if local and needed for acceptance |
| Pre-existing / unrelated defect | report, do not widen scope |
| Authorization boundary | stop, state it exactly |
| Scientific safety boundary | stop, state the firewall |
| External blocker | report evidence, do not improvise |

Never stop at the first failure. Never continue past a real boundary.

## Rules

- No success claim without command output. Unknown is `NOT ESTABLISHED`.
- Configuration is not execution; a present function is not an authorization; a committed file is not a working capability.
- Implementation and publication are separate. Do not commit or push unless told to.
- Leave no started service running at the end of the turn; record PIDs and stop them.

## Output format

- Scope, files changed, diff summary, test added, commands + exit codes, pre-existing failures, not established, boundary reached.
