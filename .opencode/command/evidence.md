---
description: Write a reproducible evidence record from supplied evidence
agent: evidence-recorder
---

Record evidence for `$ARGUMENTS`.

Write `.opencode/evidence/<YYYY-MM-DD>-<slug>.md`. Create the directory if absent. LF line endings, UTF-8 without BOM.

## Steps

1. Collect the supplied evidence: objective, acceptance criteria, commands run verbatim, exit codes, output, changed files, hashes.
2. Do not invent, soften or paraphrase a command. If output is missing for a claim, record that claim as `NOT ESTABLISHED` — do not infer it from neighbouring evidence.
3. Record `git rev-parse HEAD` and a `git status --porcelain` summary.
4. Hash every changed file: `Get-FileHash <path> -Algorithm SHA256`.
5. Redact secrets: never record tokens, keys, passwords, `.env` content, auth stores or session databases.
6. Tie every conclusion to the specific evidence that proves it. Label it `PROVEN`, `SUPPORTED`, `INFERRED`, `GOVERNANCE GAP` or `NOT ESTABLISHED`.
7. State the observation window for any "no change occurred" claim: `zero mutations observed between <t1> and <t2>`.
8. Add a reproduction section: the exact commands a different agent needs, in order.

## Test

Could a different agent, with only this record, reproduce the result? If not, add the missing command rather than the missing conclusion.

## Output format — the record file

```markdown
# <date> — <title>

## Objective
## Acceptance criteria
## Environment
branch, HEAD, dirty files
## Commands and output
verbatim, with exit codes
## Files changed
path, sha256, reason
## Verdict
per criterion: MET / NOT MET / NOT ESTABLISHED + evidence pointer
## Not established
## Reproduction
```

## Output format — the reply

- **Record** — path written, byte size.
- **Coverage** — claims recorded / claims marked `NOT ESTABLISHED`.
- **Redactions** — what was withheld from the record, by type.
- **Not established** — explicit list.
