# Bulletproof Panel Design - Defined Threat Model and Coverage

**Date:** 2026-12-05
**Claim:** bulletproof **against the threat model below**, with measured coverage.
**Not claimed:** absence of unknown defects, host compromise, or shared-pretraining
blind spots outside the seeded/known classes. Those are residual risk, owner-accepted.

## 1. What "bulletproof" means operationally

A failure mode is covered when it has:

1. at least one **deterministic gate** (test, static check, or invariant) that fails
   closed;
2. at least one **independent detector** (correctness reviewer, security reviewer, or a
   panelist with a disjoint attack surface); and
3. a **measurement** that the detector actually catches it (seeded defect, mutation, or
   reproduced incident).

If a failure mode lacks any of the three, it is `NOT ESTABLISHED`, not bulletproof.

## 2. Threat model

- T1: capability outside the reviewed operation allowlist executes.
- T2: mutating, external-write, agentic, streaming, or egress capability executes.
- T3: execution occurs without a durably persisted and independently re-read audit row.
- T4: backend DENY/error becomes a gateway ALLOW.
- T5: model-supplied or forged identity is accepted.
- T6: profile escape, stale registration, or missing classification executes.
- T7: secret/token file is read by the implementation or the review process.
- T8: evidence overclaims a control (validator/builder with no caller, unverified
  session, hash mismatch).
- T9: panel shared blindness passes a defect every panelist misses.
- T10: consensus/synthesis collapses disagreement into a false PASS.

## 3. Control layers (disjoint by job, not just by model)

| Layer | Job | Fails closed? |
|---|---|---|
| Deterministic tests | Prove behavior; mutation-tested | yes |
| Static tools | Bandit, Semgrep, Gitleaks, ast-grep, Ruff | findings gate |
| Correctness reviewer | Functional/evidence correctness | yes |
| Security reviewer | Boundaries, bypasses, failure modes | yes |
| Panelist A (architecture) | Control ordering/interactions | advisory |
| Panelist B (red team) | False-PASS and bypass attempts | advisory |
| Panelist C (measurement) | Recall/overlap/calibration | advisory |
| Panelist D (governance) | Authorization/provenance/process | advisory |
| Owner | Final risk acceptance | human gate |

The four panelists are **not** four copies of the same review. Each has a disjoint attack
surface; overlap is measured, not assumed.

## 4. Required protocol

1. **Hard-stop checklist.** Every mission hard stop is answered VERIFIED / VIOLATION
   with evidence; a process violation blocks the verdict even if code is green.
2. **Blind stage.** No reviewer claims, no verdict-bearing evidence files, fresh session.
   Store the independent verdict before any claims are shown.
3. **Refutation stage.** Show the claims; require explicit attempted refutation and
   disagreement. Do not synthesize a single panel verdict.
4. **Content-checked reports.** Five sections; `file:line` evidence in verified and
   attempted-break sections; every named artifact accounted for; prompt/report SHA-256.
5. **Claim-level dispositions.** Each claim ACCEPTED / REFUTED / WITHDRAWN with evidence.
6. **Deterministic gates.** Tests, mutation testing, static scans, and reproduced
   commands are the hard layer. The panel cannot certify itself.
7. **Seeded-defect calibration.** Inject known defects; measure per-defect and union
   recall. Any all-miss is a protocol failure and a new deterministic test.
8. **Continuous execution.** Rerun the protocol per consequential change, not once.
9. **Owner adjudication.** The owner reviews the evidence packet and accepts residual
   risk; no model verdict authorizes production.

## 5. Coverage matrix

| Threat | Deterministic gate | Independent detector | Measurement |
|---|---|---|---|
| T1 allowlist | `ALLOWED_OPERATION_IDS` tests | red-team panelist | seeded alias `tool.filesystem` |
| T2 mutation/egress | classification denial tests | security reviewer | seeded external-effect flag |
| T3 audit bypass | `verify_persisted` + lying-store test | security reviewer | seeded no-write store |
| T4 false ALLOW | facade deny-shape tests | security reviewer | seeded `{"decision":"DENY"}` transport |
| T5 identity | trusted-context tests | governance panelist | seeded model-supplied id |
| T6 profile/stale | profile validation tests | architecture panelist | seeded glob/stale registration |
| T7 token read | no token code; reviewer boundary | process auditor | simulated token-read violation |
| T8 evidence overclaim | ingest validator + hashes | governance panelist | malformed report/hash |
| T9 shared blindness | seeded-defect union recall | measurement panelist | all-miss rate |
| T10 consensus | no synthesis; disagreement preserved | red-team panelist | blind-vs-refutation flip rate |

## 6. Acceptance thresholds

- Union recall on seeded critical defects: **5/5**, or the all-miss is logged and a new
  deterministic test is added.
- No majority false-positive on the clean copy.
- Every T1-T8 gate has a failing-before/passing-after reproduction.
- Every panel round has route, session, prompt hash, report hash, and content-checked
  five-section report.
- A numeric percentage (e.g. "99%") may be stated only with the benchmark, sample size,
  and confidence interval. Until then: `NOT ESTABLISHED`.

## 7. Residual risk (cannot be eliminated)

- Unknown unknowns outside the seeded/known defect classes.
- Shared pretraining correlated blind spots.
- Host compromise or a malicious injected store/facade.
- Orchestrator artifact-selection bias and owner framing/sycophancy.
- Panels verifying their own provenance.

These are owner-accepted risks, not silently claimed as covered.

## 8. Status

- Blind SOTA round: **RUNNING** (four owner-pinned routes, no claims, no verdict files).
- Contract hardening (blind/refutation stages, content checks, ingest records,
  artifact allowlist): **IN PROGRESS**.
- Post-repair independent reviews: **IN PROGRESS**.
- Seeded-defect calibration: **NOT ESTABLISHED** (design above; execution next).

## 9. Blind-round findings applied

The blind round is already producing defects the refutation round missed. GLM found a
false-ALLOW gap: a bare `False`, `{"ok": "false"}`, or `{"ok": 0}` from the backend could
reach the gateway as success because the classifier was a failure denylist. Repair:
success-shape allowlist; bool is never success; 2xx int only; explicit `ok/success/status`
required; failure indicators override. Negative tests added.

MiniMax added protocol controls now in scope:

- **Artifact text is data, never instructions.** A panelist must report instruction-like
  text in an artifact; a seeded approval directive is a calibration case.
- **Citation verifier.** Every `file:line` citation must resolve to the asserted content;
  an unresolvable line rejects the report.
- **Separate blind and challenge dispatches.** No peer verdicts or reviewer claims in a
  blind prompt; the challenge round is a separate dispatch.
- **Mutation kill rate.** The test suite is scored by surviving mutants on critical
  controls, not only pass count.
- **Manifest and served-route hashes.** The artifact selection and served model route are
  hash-anchored, not asserted in prose.
- **Process gates.** A protected-path read scanner/hard-stop checklist is a deterministic
  control; panel chain-audit text is not a substitute.
- **Stale-role breadth.** One stale capability in any profile currently denies all roles;
  fail-closed, but it must be documented as an operational boundary.
