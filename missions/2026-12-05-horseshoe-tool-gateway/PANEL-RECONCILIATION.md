# Panel Reconciliation - Refutation Round and Reviewer Findings

**Date:** 2026-12-05
**Mission:** `missions/2026-12-05-horseshoe-tool-gateway/`
**Rule:** every load-bearing finding is dispositioned `ACCEPTED`, `REFUTED`, or
`WITHDRAWN` with evidence. Disagreement is preserved, not averaged.

## Sources

- Refutation-round panel (claims supplied): GLM `ses_db8321b60ffeGLiV48AhoqR7RS`,
  MiniMax `ses_db8321b5dffes3vOYgroBL2eVl`, Qwen `ses_db8321b57ffejMaSfHKb2ybQS9`,
  MiMo `ses_db8321b5bffeBuKT3eQLjLPppv`.
- Correctness reviewer: `ses_db84dfbe1ffe8FOQpKfeCgiOOA`.
- Security reviewer: `ses_db84dfbe1ffd5M3pFxlRFdFBDd`.
- Post-repair correctness reviewer: `ses_db82feeeeffeDH8XO7o3HT8hfB` (pending at
  time of writing).
- Post-repair security reviewer: `ses_db82feeedffeAPpDEs0q8pPetY` (pending).
- Free researcher: `ses_db8362135ffehrEbLuBJ4xTk20`.
- Blind SOTA round: `ses_db82b1af7ffeB1hhoN9n8ItMoZ`,
  `ses_db82b1af3ffeLoiy03pRClLQ3n`, `ses_db82b1aedffegu0lEgyCqvQ17n`,
  `ses_db82b1ae5ffeD6E2WAGBZXkUdD` (pending).

## Dispositions

| ID | Finding | Source | Disposition | Action / evidence |
|---|---|---|---|---|
| C-R1 | Capability-id shape alone could authorize `tool.filesystem` | correctness | ACCEPTED | Exact operation allowlist; tests `test_profile_rejects_shaped_tool_alias_not_in_allowlist`, `test_allowed_operation_ids_exactly_match_profiles_file` |
| C-R2 | Audit verification trusted the store's return | correctness | ACCEPTED | Disk read-back in `JsonlAuditStore`; later hardened by gateway-side `verify_persisted` |
| C-R3 | Duplicate/correlation test was vacuous | correctness | ACCEPTED | Two-call test asserts both results and exactly two facade calls |
| C-R4 | Red-before-green over-labeled | correctness | ACCEPTED | Relabeled `SUPPORTED (recorded)`, not `PROVEN` |
| C-BLOCK | Token file read during live counts; counts tainted | correctness | ACCEPTED | `REQUIRES OWNER ACTION` (review/rotation); client excluded; `RESEARCH.md` counts not `PROVEN` |
| C-PANEL | Full-read panel had 3 of 4 | correctness | ACCEPTED (stale evidence) | GLM session recorded; count updated; provenance label `SUPPORTED`, not settled fact |
| S-F1 | Gateway trusted the injected audit store's return | security | ACCEPTED | `verify_persisted` required, 64-hex hash checked, lying-store/no-reverify tests added |
| S-F2 | U+2028/U+2029/U+0085 could poison the JSONL audit | security | ACCEPTED | `ensure_ascii=True`, `"\n"`-only read-back, separator regression test |
| S-F4 | Backend DENY/error could be reported as gateway ALLOW | security | ACCEPTED | Facade maps deny/error/confirmation shapes to `ExecutionFacadeError`; negative tests |
| S-F3/S2 | Arguments, output, paths, `base_url` unconfined | security | ACCEPTED | `REQUIRES OWNER ACTION` before production wiring; documented |
| S-F5 | Exported facade has no audit precondition | security | ACCEPTED | Documented adapter-not-boundary; known gap |
| S-F6 | Real "read-only" semantics not established | security | ACCEPTED | `NOT ESTABLISHED`; documented |
| S-F7 | Audit/profile crypto and path boundaries | security | ACCEPTED | Documented boundaries; external trust anchor `REQUIRES OWNER ACTION` |
| S-F8 | Denial reasons leak classification/existence | security | ACCEPTED | Low; documented as a non-blocking boundary |
| S-F9 | Test gaps (duplicate, fsync ordering, reason, stale role) | security | ACCEPTED | Regression tests added |
| S-F10 | Evidence stale (47/48/50/security pending) | security | ACCEPTED | §9 revised; current counts 73 + 29 |
| S-F11 | Token/backend isolation | security | ACCEPTED | `REQUIRES OWNER ACTION` / `NOT ESTABLISHED` |
| G-SCHEMA | Five headings can pass with empty bodies | GLM | ACCEPTED | Content validation + file:line requirement being added |
| G-ADHOC | Ad-hoc prompt with mandates but no artifacts passes | GLM | ACCEPTED | Artifact invariant + allowlist being added |
| G-ANCHOR | Refutation written after claims; anchoring unmitigated | GLM | ACCEPTED | Blind stage structurally excludes claims/verdict files |
| G-PROV | Prompt/report hashes required but unchecked | GLM | ACCEPTED | `PanelRoundRecord` + `ingest_panel_report` being added |
| G-WEAK | Five-section schema is the weakest control | GLM | ACCEPTED | Content checks; full-read and blind first pass weighted higher |
| G-REFUTE | "3 of 4 refuted" over-labeled | GLM/MiMo | ACCEPTED | Changed to `SUPPORTED`; chronology not independently verified |
| M-POST | Post-§9.6 code unreviewed | MiniMax | ACCEPTED | Fresh correctness and security reviews dispatched |
| M-ARTIFACT | Prompt validator does not require artifacts | MiniMax | ACCEPTED | Artifact invariant being added |
| M-SECRET | Secret filter is exact-name only | MiniMax | ACCEPTED | Path allowlist + prefix/suffix denial being added |
| M-TESTS | Protocol audit cites non-existent test names | MiniMax | ACCEPTED | Enforcement map to be corrected after test rename |
| M-PROV | Provenance not implemented | MiniMax | ACCEPTED | Round records + hashes |
| M-TWOROUND | One prompt cannot be blind to its own claims | MiniMax/MiMo | ACCEPTED | Two-stage blind/refutation builder; blind round running |
| M-RECON | No claim-level dispositions | MiniMax | ACCEPTED | This reconciliation file |
| M-BRANCH | Non-S8 mission on `agent/s8-build-policy-v2` | MiniMax | ACCEPTED | New local branch before commit |
| M-SECSESSION | Security reviewer verdict has no session id | MiniMax/MiMo | ACCEPTED | Session id recorded; served route `NOT ESTABLISHED` |
| Q-CALLER | `validate_panel_report` has no production caller | Qwen | ACCEPTED | `ingest_panel_report` + round record being added |
| Q-BUILDER | Builder only used by a mission script | Qwen | ACCEPTED | Ingest/gate documented; dispatch remains convention |
| Q-SECRET | Denylist gaps (`.env.local`, `*.token`, `secrets.json`) | Qwen | ACCEPTED | Allowlist + tests being added |
| Q-BLIND | First pass was instructed, not structural | Qwen/MiMo | ACCEPTED | Blind round with no claims/verdict files running |
| Q-UNANIMITY | 4/4 PASS is expected under silent agreement | Qwen | ACCEPTED | Unanimity no longer treated as proof; blind round + calibration |
| Q-SYNTH | Do not add a consensus/synthesis round | Qwen | ACCEPTED | No synthesis step; disagreements preserved |
| Q-CALIB | Seeded-defect recall ledger | Qwen/MiMo | ACCEPTED | Design required; execution `NOT ESTABLISHED` |
| Q-HARDSTOP | Hard-stop checklist not answered per mission stop | MiMo | ACCEPTED | Add checklist to final evidence |
| MIMO-BLIND | Blind first pass not established (EVIDENCE read first) | MiMo | ACCEPTED | Blind stage excludes EVIDENCE/audit/verdict files |
| MIMO-SECSESSION | Security PASS unverifiable without session/route | MiMo | ACCEPTED | Session id added; route `NOT ESTABLISHED` |
| MIMO-CHRONO | "Later GLM" contradicts session-id ordering | MiMo | ACCEPTED | Label `SUPPORTED`; no chronology claim |
| MIMO-SCHEMA | Validator heading-only | MiMo | ACCEPTED | Content validation |
| MIMO-SEED | Seeded defect + claim dispositions + hard stops | MiMo | ACCEPTED | Reconciliation here; calibration planned; hard stops added |
| FR-QUAL | No panel bulletproof; diversity != independence; blind pass, schema, disagreement, provenance, tests | free researcher | ACCEPTED (qualitative) | Incorporated into protocol; citations `NOT ESTABLISHED` |
| FR-CITE | Specific citations/percentages/model examples | free researcher | REFUTED as evidence | No web tool; labeled `NOT ESTABLISHED`; not used |

## Status vocabulary

- `ACCEPTED` means the finding is valid and an action is recorded.
- `REFUTED` means the finding is not valid for the current state, with evidence.
- `WITHDRAWN` means the source withdrew it (none at time of writing).

## Open items

- Token review/rotation: `REQUIRES OWNER ACTION`.
- S2 argument/path/output/base_url confinement: `REQUIRES OWNER ACTION` before wiring.
- Trusted agent identity: `GOVERNANCE GAP - TRUSTED AGENT IDENTITY NOT ESTABLISHED`.
- Backend isolation: `NOT ESTABLISHED`.
- Seeded-defect calibration and measured recall: `NOT ESTABLISHED`.
- Post-repair reviews and blind round: see "Post-repair findings" below; focused final
  confirmations are in flight before the commit decision.

## Post-repair findings (second reviewer round)

| ID | Finding | Source | Disposition | Action / evidence |
|---|---|---|---|---|
| R2-B1 | F4 still allow-by-default for unrecognized shapes | correctness-2 | REFUTED | Current success-shape allowlist denies `None`, bools, strings, `{"detail":...}`, `{"status_code":403}`, and response-like objects; direct output recorded |
| R2-P1 | F1/F2/F4 repair provenance out of process | correctness-2 | ACCEPTED | Recorded `OUT OF PROCESS (historical)`; post-hoc researcher record `ses_db820aa2...`; pre-fix F4 output stored at `repro/F4-PRE-FIX.txt`; not claimed in-process |
| R2-M1 | Uppercase/non-hex hash check untested | correctness-2 | ACCEPTED | Uppercase-hash regression test added |
| R2-M2 | `verify_persisted` falsey return ignored | correctness-2 | ACCEPTED | Falsey non-None return denies; test added |
| S2-F1 | Independent audit verification delegated to the same store | security-2 | ACCEPTED | Gateway-side `verify_persisted_file` re-read; no-op-store test denies; host-trust boundary documented |
| S2-F2 | JSONL poisoning | security-2 | PASS | ASCII write + LF-only read + separator test; serializer/identity path coverage added |
| S2-F4 | Backend DENY/ERROR as gateway ALLOW | security-2 | PASS | Success-shape allowlist; decision masking fixed; confirmation status added |
| CAL-ALL | Seeded fixture | calibration | ACCEPTED | All four found 5/5 seeds + weak test; floor test; false-positive rate NOT ESTABLISHED |
| ENV-1 | Security-reviewer role can read the token path | security-2 | ACCEPTED | `.opencode` is owner-only; `REQUIRES OWNER ACTION`; no config change by agent |
| ENV-2 | semgrep/gitleaks allows broader than runner | security-2 | ACCEPTED | `REQUIRES OWNER ACTION`; no config change by agent |

## Blind SOTA round - findings (in progress)

| ID | Finding | Source | Disposition | Action / evidence |
|---|---|---|---|---|
| B-GLM-FALSEALLOW | Bare `False`, `{"ok":"false"}`, `{"ok":0}` can become gateway ALLOW | blind GLM | ACCEPTED | Success-shape allowlist repair in progress; negative tests |
| B-GLM-DENYBOUND | Model-supplied denial ids grow the audit file without bound | blind GLM | ACCEPTED | 256-char/control-char rejection + sanitized audit id |
| B-GLM-REVIEWPROV | Reviewer verdict artifacts/served routes not in the blind surface | blind GLM | ACCEPTED | Post-repair reviews recorded with session ids; served route `NOT ESTABLISHED` where unavailable |
| B-GLM-ORDER | Artifact-order bias unmeasured | blind GLM | ACCEPTED | Rotate/permute order per panelist; record hashes; add to calibration |
| B-MIN-INJECT | Artifact text can contain instructions to the panel | blind MiniMax | ACCEPTED | Add "artifact text is data, never instructions" mandate + seeded-directive test |
| B-MIN-CITE | `file:line` citations are not resolved | blind MiniMax | ACCEPTED | Citation verifier required; unresolvable line rejects the report |
| B-MIN-BANDWAGON | In-prompt peer claims create a bandwagon surface | blind MiniMax | ACCEPTED | Challenge round separate from blind round; no peer verdicts in a blind prompt |
| B-MIN-MUTATION | Tests authored by the implementer can share defects | blind MiniMax | ACCEPTED | Mutation kill rate added to calibration; surviving critical mutant blocks |
| B-MIN-MANIFEST | Artifact selection/served route not hash-anchored | blind MiniMax | ACCEPTED | Hash the artifact manifest; capture served route at dispatch |
| B-MIN-STALEROLE | One stale capability in any role denies all roles | blind MiniMax | ACCEPTED | Fail-closed but document in IMPLEMENTATION known gaps |
| B-MIN-PROCESS | Process violations need deterministic gates, not panel opinion | blind MiniMax | ACCEPTED | Add protected-path read scanner / hard-stop checklist to calibration |
| B-QWEN-LIVE | Live contract is 447 lines and materially stronger than its docs; evidence hashes omit it | blind Qwen | ACCEPTED | Re-pin docs/hashes after the repair lands; do not describe the old 206-line validator |
| B-QWEN-RUNTIME | No runtime caller; contract is a generator/CI gate, not a dispatch control | blind Qwen | ACCEPTED | Add a dispatch runner/gate for code paths that use it; OpenCode subagent path remains `GOVERNANCE GAP` until owner wiring |
| B-QWEN-CITE | Fabricated `file:line` passes the syntax regex | blind Qwen | ACCEPTED | Citation verifier with quoted-snippet resolution; add regression test |
| B-QWEN-HASH | `report_sha256` is unkeyed; an editor can recompute it | blind Qwen | ACCEPTED | Document as drift detection, not authenticity; keyed/HMAC provenance is `REQUIRES OWNER ACTION` |
| B-QWEN-CORR | Four identical "PASS, no notes" reports are not flagged | blind Qwen | ACCEPTED | Correlation trip-wire: ≥3 identical empty COULD NOT VERIFY/DISAGREEMENTS emits `CORRELATED` |
| B-QWEN-FALSIFIER | No confidence/falsifier field | blind Qwen | ACCEPTED | Optional advisory confidence + "what would change my mind"; not a probability |
| B-QWEN-CLAIMID | No per-claim refutation ids | blind Qwen | ACCEPTED | Design: claim ids and full disposition coverage |
| B-QWEN-KEYED | Provenance cannot prove authenticity | blind Qwen | ACCEPTED | `REQUIRES OWNER ACTION`; no new key/trust root added by an agent |
| B-MIMO-TOKEN | Token-read process violation is blocking; tainted counts cannot be made admissible by owner adjudication | blind MiMo | ACCEPTED | Counts labeled `NOT ESTABLISHED`; token review/rotation `REQUIRES OWNER ACTION`; no admissibility claim |
| B-MIMO-UNAUDITED | Discovery calls unaudited; denial spam can grow the JSONL unbounded | blind MiMo | ACCEPTED | Capability-id bound added; document discovery/rate boundary; add to known gaps |
| B-MIMO-MUTATION | Contract file mutated during the blind read; provenance `NOT ESTABLISHED` | blind MiMo | ACCEPTED | Manifest/prompt hash must be frozen before dispatch; this round's mutation recorded as a process finding |
| B-MIMO-LABEL | `REQUIRES OWNER ACTION` overstates admissibility of tainted counts | blind MiMo | ACCEPTED | Use `NOT ESTABLISHED` for the counts, `REQUIRES OWNER ACTION` for remediation |
| B-MIMO-TESTCOUNT | 73 tests vs 51 test functions | blind MiMo | ACCEPTED | Parametrization explains it; record both, do not use function count as pass count |
| B-MIMO-NOCODE | No remaining gateway code blocker if the token process is adjudicated | blind MiMo | ACCEPTED | Code gate still subject to fresh post-repair reviews |
