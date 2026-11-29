---
description: Implement one scoped change plus the test that proves it
agent: implementer
---

Implement `$ARGUMENTS`.

## Before editing

1. Read the brief and the exact files involved. Read each file you will change in full before changing a line of it.
2. Establish the baseline: `git status --short`, current branch, and the relevant test subset. Record pre-existing failures now so you can classify them later.
3. Check authority. If the change is outside the stated scope, touches an authority document, a frozen contract, CI, dependencies, or an untracked file of unknown provenance, **stop** and state the exact boundary. Do not guess and do not widen scope.
4. Confirm the defect or missing behaviour empirically against the real code path. Do not patch from a description.

## Change

5. Choose the smallest coherent change that satisfies the acceptance criteria. Reuse existing abstractions; do not add a parallel implementation.
6. Do not refactor beyond the brief. Do not rename, move or delete files.
7. Add or update a test that **fails without the change and passes with it**. Never weaken, skip or delete an existing test to get green.
8. Verify the failure path where the behaviour warrants it: invalid input, denied action, missing evidence, cleanup.

## After editing

9. Run only the targeted tests and lint for the files touched:
   `.\.venv\Scripts\python.exe -m pytest <paths> -q`
   `ruff check <paths> --select E9,F`
10. Classify any failure: your change (fix it), pre-existing (report it, do not "fix" it), environment (report `BLOCKED`).
11. Show `git diff` before declaring done. Do not commit or push.

## Output format

- **Scope** — what was asked, one line.
- **Files changed** — path plus one-line reason.
- **Diff summary** — what the diff does, not a restatement of the code.
- **Test added/updated** — name, and the assertion that fails without the change.
- **Commands run** — verbatim, with exit code and result.
- **Pre-existing failures** — or `NONE OBSERVED`.
- **Not established** — explicit list.
- **Boundary reached** — `NONE`, or the exact authorization needed.
