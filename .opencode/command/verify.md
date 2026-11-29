---
description: Run the stated acceptance commands and report raw output
agent: tester
---

Verify `$ARGUMENTS` against its stated acceptance criteria.

Run only what is needed to prove or disprove each criterion. Do not modify files.

## Steps

1. Read the acceptance criteria as written. List them; do not re-interpret them into something easier to pass.
2. Record the starting state: `git status --short`, branch, `git rev-parse HEAD`.
3. For each criterion, name the exact command that tests it. Run commands verbatim, no extra flags, no loosened selection.
4. Capture raw output: exit code, pass/fail counts, and the failure text if any. Truncate only with an explicit marker, never to hide a failure.
5. Distinguish a **passing test** from **proof of the property**. Say what each command does not cover.
6. Check the failure path where the criteria imply one: invalid input rejected, unauthorised action denied, cleanup performed.
7. Do not re-run to obtain a different result. A flaky result is reported as flaky.
8. Do not delete, skip or loosen anything to reach green. If a test is wrong, report it — do not edit it.

## Output format

- **Criteria** — numbered, as stated.
- **Per criterion** — `MET` / `NOT MET` / `NOT ESTABLISHED`, the command, exit code, and the raw output that proves it.
- **Not covered** — what the commands do not prove.
- **Environment** — branch, HEAD, dirty files relevant to the run.
- **Verdict** — one line. No claim without output above.
