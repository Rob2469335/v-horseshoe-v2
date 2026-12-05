# Repair review panel packet

Read the actual mission files, gateway package, tests, and evidence (never secrets,
tokens, or protected data). You are one of four Go panel members. Opinions only; no
commands, edits, implementation, or commit authority.

Context: standalone read-only gateway library; 48 tests; production identity
`GOVERNANCE GAP`; backend isolation `NOT ESTABLISHED`; profiles synthetic.

Findings: R1 id shape still accepts `tool.filesystem`; proposed pinned operation
allowlist + test. R2 gateway trusts injected audit store; proposed independent
`verify_record`, no-write-store test, duplicate test fix. R3 a test's second call is
outside profile and unasserted; proposed in-profile + `second.ok` + 2 facade calls.
R4 red-before-green is narrative; proposed label `NOT ESTABLISHED`/preserve hashes.
S2 arguments/output/path/base_url not confined; proposed document + owner action.

Questions: smallest coherent fixes? remaining bypasses? what must not be claimed?
Is a local commit permissible with these labels? Answer <=500 words, label claims
`PROVEN`/`SUPPORTED`/`INFERRED`/`NOT ESTABLISHED`. No consensus-by-agreement.