---
name: Test and repair
description: How to diagnose a failing test, fix the root cause and prove the fix
---

## Loop

1. **Reproduce** — run the exact failing command. Never fix from the log alone.
2. **Localise** — read the assertion, then the code it exercises. Find the smallest input that fails.
3. **Classify** — is the defect in the code, in the test, or in the environment?
   - Environment (missing service, wrong path, permissions) → report `BLOCKED`, do not "fix" it by weakening the test.
4. **Fix the cause** — smallest change that makes the failure impossible, not just invisible.
5. **Re-run the same command** — same flags, same selection.
6. **Guard the regression** — add or extend a test that fails without the fix.

## Never

- Delete or skip a test to get green.
- Loosen an assertion without proving the old one was wrong.
- Claim a pass without the command output.

## Report

Command, exit code, pass/fail counts, the failing assertion before and after, and the diff.
