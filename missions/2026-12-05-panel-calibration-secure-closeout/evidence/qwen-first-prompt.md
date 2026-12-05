# Local Qwen First Attempt — Evaluator Boundary Review

Preserved before dispatch. No DeepSeek solution included.

Read-only. Do not edit, execute account/ACL/Hyper-V commands, or access credentials.

Task: propose the minimum acceptance tests for a Windows evaluator boundary that protects
a calibration answer key from the agent user. The boundary uses a separate low-privilege
evaluator identity and restrictive filesystem ACLs; the agent submits findings, the
evaluator scores them, and the key is never returned.

List 10 tests covering reviewer read/list/overwrite denial, evaluator read/score, key
non-disclosure in output/log/errors, unauthorized submissions, setup dry-run safety, and
preservation of existing data. For each: expected result and whether it requires a real
Windows identity/ACL or can be mocked. Keep under 300 words. Do not write code. Do not run
anything.
