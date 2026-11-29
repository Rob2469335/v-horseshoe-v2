# Independent audit verdict — http-get-v1 — 2026-11-19 (PRESERVED)

Status: **STOP — DO NOT APPLY.** Package returned to investigation.
Author: independent audit (reported by owner). Preserved verbatim-in-substance by the orchestrator.

## Disposition

The audit changes the disposition of the entire package. Most serious: **F-01 — the staged agent
configuration may silently destroy existing permission rules while failing to grant the new
capability.** Therefore the previously reported 30 passing tests did not establish that the
migration was safe.

## Priority findings (as reported)

| Priority | Finding | Why it matters |
|---|---|---|
| P0 | F-01 YAML insertion defect | Corrupts agent permissions and nullifies the new capability |
| P0 | F-02 Backup ordering | A partial application may become unrecoverable through the designed rollback |
| P0 | F-03 Rollback validation | Failed validation can leave a partially restored repository |
| P1 | F-05 Redaction boundary leak | Potential disclosure of credentials in HTTP response output |
| P1 | F-04 Missing tests | Existing tests failed to detect critical defects |
| P1 | F-07–09 | Migration authorization and integrity enforcement weaknesses |
| P2 | F-06, F-10–12 | Authentication, contract consistency, information exposure, operational issues |

## Specific claim to verify (A)

The auditor recommends changing `idx + 3` → `idx + 2` in the staging generator.
Not accepted on arithmetic; must be established against the actual YAML structure.

Relevant code (orchestrator): `tools/opencode-maint/stage_http_get.py` —
`insert_at = min(len(lines), idx + 3)`, where `idx` is the line matching the *`resource:`* line.

## Specific concern to verify (B) — transaction safety

- Complete pre-image backup before the first replacement.
- Verification of every backup before restoration.
- No partial restoration if validation fails.
- Recovery behavior when Windows locks a target file.
- Independent verification of restored hashes.
- A successful ordinary rollback test is insufficient.

## Authorization decision (as reported)

| Operation | Decision |
|---|---|
| Read-only investigation | AUTHORIZED |
| Researcher delegation | REQUIRED |
| Independent reproduction | REQUIRED |
| Repair design | After reconciliation |
| Source modifications | Not yet authorized |
| `--apply http-get-v1` | **PROHIBITED** |
| `/tools/execute` exposure | Not authorized |
| MCP exposure through OpenCode | Not authorized |

## Required process

1. Preserve this audit. 2. Delegate Researcher to investigate all 12 findings. 3. Researcher
independently reproduces. 4. Orchestrator reconciles against source/runtime. 5. Classify each
ACCEPTED / REFUTED / WITHDRAWN. 6. Only then authorize remediation. 7. Adversarial tests + fresh
independent review. 8. Update durable evidence.

## Orchestrator note

The full audit text (with its own file:line citations) was not provided to this session; the
researcher works from the table above. Findings F-06 and F-10–12 are therefore under-specified
and must be treated cautiously.
