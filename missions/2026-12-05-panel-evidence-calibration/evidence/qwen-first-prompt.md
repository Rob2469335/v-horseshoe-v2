# Local Qwen First Attempt — Panel Evidence Tests

Preserved before dispatch. No DeepSeek solution included.

Read-only. Do not edit, execute, access credentials, or run host/Hyper-V commands.

Task: propose the minimum set of negative tests for two new plain-code helpers:

1. A deterministic citation verifier that resolves `path:line` / `path:start-end`
   citations in panel reports to actual repository files and line ranges. It must not
   claim semantic support.
2. A reviewer-correlation trip-wire that warns when reviewers agree without independent
   justification, but must not treat textual similarity as statistical independence.

List at least 8 concrete test cases total, including fabricated/out-of-range citations,
missing files, reversed ranges, malformed syntax, four identical PASS reports, legitimate
identical conclusions with different evidence, and reports that refute each other. State
the expected result for each. Keep under 300 words. Do not write code. Do not run anything.
