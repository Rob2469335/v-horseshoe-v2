---
description: Diagnose one failing test, fix the root cause and re-run
agent: repairer
---

Repair `$ARGUMENTS`. One failure at a time.

## Steps

1. **Reproduce.** Run the exact failing command, same flags, same selection. Never fix from a pasted log or a summary.
2. **Read the assertion** that failed, verbatim, and the code it exercises. Quote it.
3. **Localise.** Find the smallest input that still fails. Bisect with `-k`, `-x`, or a one-line script rather than reading the whole suite.
4. **Classify:**
   - defect in the code → fix the code;
   - defect in the test (the assertion is wrong) → only change it after proving the old assertion was wrong, and say how;
   - environment or missing dependency → report `BLOCKED`; do not fix it by weakening the test.
5. **Root cause, not symptom.** State what makes the failure impossible, not what hides it. No `try/except: pass`, no `skip`, no loosened assertion, no deletion.
6. **Fix the smallest thing** that removes the cause. Do not refactor the module while you are in it.
7. **Re-run the same command.** Report exit code and counts.
8. **Guard the regression** if the failure was not already covered by a test that now exercises it.
9. If the same failure survives three distinct fix attempts, stop and report the diagnosis instead of adding a fourth workaround.

## Rules

- A pass claim requires the command output in this report.
- Unrelated pre-existing failures stay untouched; list them separately.
- Anything you could not determine is `NOT ESTABLISHED`.
- If the fix would require an authorization you do not hold, stop and name it.

## Output format

- **Failure** — command, exit code, the failing assertion verbatim.
- **Root cause** — mechanism, with `path:line`.
- **Change** — files and the minimal diff intent.
- **Re-run** — command, exit code, pass/fail counts.
- **Pre-existing failures** — or `NONE OBSERVED`.
- **Not established** — explicit list.
