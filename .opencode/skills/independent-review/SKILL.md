---
name: Independent review
description: How to review a change without trusting the implementer's account of it
---

## Method

1. Read the **requirement** first, not the diff. Write down what "done" means.
2. Read the changed files yourself. Do not read the implementer's summary until you have formed a view.
3. Check the diff **and** the surrounding code the diff relies on.
4. Ask: can this pass while being wrong? Look for tests that cannot fail.
5. Look for the missing case: empty, oversized, concurrent, cancelled, denied, unauthorised.

## What to report

- Severity (`BLOCKING` / `HIGH` / `LOW` / `INFO`), `file:line`, the defect, why it matters, the smallest fix.
- What you could not verify (no shell, no git, outside the worktree).
- An explicit `BLOCKING: <n>` final line.

## Do not

- Re-implement the change in the review.
- Praise; report defects and gaps.
- Accept "tests pass" as evidence unless you saw the output.
