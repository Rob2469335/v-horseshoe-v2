# MISSION: Resume Panel Upgrade — Evidence Verification and Calibration

## FIRST ACTION

Save this complete mission to:

`missions/2026-12-05-panel-evidence-calibration/MISSION.md`

Read it back and report:
- Repository-relative and absolute path.
- UTF-8 byte size.
- Line count.
- Full SHA-256.
- Confirmation that the saved file matches this mission.

Then STOP and wait for `/goal`.

Do not begin research or implementation before receiving `/goal`.

---

## OBJECTIVE

Resume the existing panel-upgrade mission independently of the OAEP Hyper-V pilot.

The panel must become better at:

1. Independently finding defects.
2. Challenging evidence rather than accepting assertions.
3. Identifying reviewer agreement that lacks independent justification.
4. Measuring actual model performance under harder, controlled conditions.

The panel remains advisory. Deterministic tests and explicit owner authorization remain authoritative.

**Do not make panel-upgrade progress conditional on OAEP pilot completion.** Continue plain-code research, tests, calibration, and proposed improvements independently. OAEP isolation and tool-access work may proceed on its own track.

## AUTHORIZATION BOUNDARIES

Authorization is limited to plain code, tests, research, and proposed diffs.

You may create and modify files only inside:
- `missions/2026-12-05-panel-evidence-calibration/`
- `tests/`

Existing protected files may be read for research but not modified.

Proposed changes to protected files must be saved as separate reviewable patches inside the mission directory.

The following restrictions are mandatory:

- No writes to `.opencode/**`.
- No writes to `AGENTS.md`.
- No writes to `skills/**`.
- Do not modify the existing panel contract without explicit authorization.
- Do not read, print, hash, copy, move, or modify credential files or credential values.
- No host or Hyper-V commands.
- No token operations or environment changes.
- No Git staging, commit, push, reset, rebase, stash, or clean.
- Preserve all existing panel evidence, calibration results, session IDs, and original Qwen attempts.
- Do not overwrite, replace, or silently discard previous attempts or reports.
- Do not claim implementation or verification that has not actually occurred.

If a required change falls outside these boundaries, prepare a proposal and identify the required owner authorization. Do not perform the change.

## DISPATCH AND MODEL-PARTICIPATION RULES

Before every model dispatch:

1. Verify that the exact requested route is available.
2. Use the configured four-model panel without silent substitutions.
3. Record requested model identity and actual served model identity.
4. Record session IDs and dispatch outcomes.
5. Preserve original prompts, attempts, outputs, and relevant evidence.
6. Distinguish unavailable routes, failed dispatches, refusals, incomplete responses, and useful findings.

Use local Qwen first for eligible engineering attempts.

Preserve and report its original attempt, including refusal, failure, delay, or useful findings. Do not replace an unsuccessful first attempt with a later result and present the later result as the original.

Do not fabricate model participation, tool use, route availability, capability, or evidence.

A model's assertion that it inspected something is not proof that it did. Where possible, corroborate participation and evidence through deterministic records.

## OBJECTIVE 1 — DETERMINISTIC CITATION VERIFIER

Build a deterministic verifier that checks whether evidence citations resolve to actual repository evidence.

At minimum, verify:

- Cited files exist.
- Cited line ranges exist.
- Line ranges are valid and within file boundaries.
- Referenced text or evidence anchors resolve.
- Referenced hashes and versions match where applicable.
- Missing, stale, malformed, or out-of-range citations fail validation.

Create negative tests covering:

1. Fabricated citation such as `gateway.py:999999`.
2. Citation to a deleted or nonexistent file.
3. Invalid or reversed line ranges.
4. Stale file hash.
5. Citation to a different version of a file.
6. Malformed citation syntax.
7. Evidence anchor that no longer exists.

The verifier must distinguish two separate questions:

**Deterministic resolution:** Does the cited evidence exist, and does the reference resolve to the claimed location and version?

**Semantic support:** Does that evidence actually support the associated claim?

The deterministic verifier may establish the first. It must not claim to establish the second merely because a file and line range resolve.

Semantic support remains an independent review responsibility.

Report exactly what the verifier establishes and what remains outside its capability.

## OBJECTIVE 2 — REVIEWER-CORRELATION TRIP-WIRE

Develop a trip-wire that detects suspicious reviewer agreement.

The purpose is to identify agreement without independent justification, not to force reviewers to disagree.

Test at least these cases:

1. Four identical `PASS` reports with no meaningful notes.
2. Near-identical reports with superficial wording changes.
3. Identical unsupported claims repeated across reviewers.
4. Legitimately identical conclusions supported by different evidence.
5. Reports that explicitly challenge or refute another reviewer's findings.
6. Different conclusions supported by independently resolved evidence.

The trip-wire must:

- Identify suspicious similarities in findings, reasoning, evidence references, and unsupported assertions.
- Distinguish shared conclusions from shared justification.
- Recognize when reviewers independently reach the same conclusion using different evidence.
- Preserve all underlying reviewer reports and evidence.
- Produce an explicit review warning rather than automatically rejecting a panel result.

Do not claim statistical independence from textual differences alone.

Document the limits of the detector, including false positives and cases it cannot reliably distinguish.

## OBJECTIVE 3 — HARDER CALIBRATION

Improve the existing calibration beyond the current five-seed floor test.

Create controlled calibration fixtures that include:

- Interacting defects.
- Multi-file defects.
- Multi-source evidence requirements.
- Clean controls with no defect.
- Hidden holdout fixtures.
- Repeated trials.
- False-positive opportunities.
- Cases where the correct answer is `NOT ESTABLISHED`.

Answer keys must not be accessible to reviewers during evaluation.

Do not rely on obscure filenames as a substitute for access control.

Test the actual filesystem, tool, and permission boundary used to protect answers.

For each evaluation, record:

- Fixture identity.
- Access permissions.
- Enforcement mechanism.
- Negative-test results.
- Whether answer-key access was prevented.
- Number of trials.
- Sample size.
- Findings and misses.
- False positives.
- Unsupported claims.
- Evidence quality.
- Reproducibility limitations.

Test whether the answer-key boundary actually works. A documented intention or a hidden filename is not proof of enforcement.

Use repeated trials where appropriate. Report sample-size limitations and avoid unsupported statistical significance claims.

Do not describe a fixture as hidden or blind unless the access boundary was actually tested.

## OBJECTIVE 4 — MODEL COMPARISON

Compare model performance using evidence-backed measures only.

Report:

- Unique valid findings.
- Findings shared across models.
- Shared misses.
- False positives.
- Unsupported claims.
- Evidence quality.
- Citation-resolution quality.
- Reproducibility.
- Performance on clean controls.
- Performance on interacting and multi-file defects.
- Correct use of `NOT ESTABLISHED`.

Do not assign model specialties, rankings, or superiority without sufficient evidence.

The existing five-seed calibration remains a floor test, not a model ranking.

Do not treat repeated identical findings as multiple independent discoveries without examining their evidence and provenance.

Distinguish:

- A finding that is correct.
- A finding supported by resolving evidence.
- A finding independently reproduced.
- A finding that remains unverified.

## OBJECTIVE 5 — PRESERVE EXISTING PANEL WORK

Preserve the existing implementation and its evidence.

Protected existing work includes:

- `tools/panel_dispatch_contract.py`
- Its 60 contract tests.
- Blind-review and refutation stages.
- Five-section report requirements.
- Existing calibration fixtures and results.
- Existing panel reports and session IDs.
- Availability-first panel skill.
- Compensation matrix.

Do not modify protected files without explicit authorization.

Read and assess the existing work before proposing changes. Avoid duplicating functionality that is already implemented and tested.

Where improvements require changes to protected files, create separate, reviewable proposed patches inside:

`missions/2026-12-05-panel-evidence-calibration/`

Clearly identify the target file, relevant lines, proposed behavior, rationale, tests, and authorization required.

Preserve the distinction between existing proven behavior and proposed future enforcement.

## REQUIRED DELIVERABLES

Produce the following, to the extent authorized and supported by evidence:

1. Deterministic citation verifier and tests.
2. Reviewer-correlation trip-wire and tests.
3. Harder calibration fixtures.
4. Hidden-answer access-control tests.
5. Repeated-trial results.
6. Evidence-based model comparison report.
7. Proposed diffs for protected panel files.
8. Exact file-and-line evidence.
9. Artifact hashes.
10. Verdict-first final report.

For each deliverable, distinguish:

- Implemented behavior.
- Tests actually executed.
- Static checks actually performed.
- Results that were independently reproduced.
- Proposed changes not yet applied.
- Work blocked by authorization or missing capabilities.

Use these evidence labels consistently:

- **PROVEN** — directly demonstrated by reproducible evidence.
- **SUPPORTED** — evidence supports the claim but does not fully establish it.
- **NOT ESTABLISHED** — evidence is insufficient or the test was not performed.
- **GOVERNANCE GAP** — required authority, enforcement, or ownership is missing.
- **REQUIRES OWNER ACTION/AUTHORIZATION** — work cannot proceed within current boundaries.

Never convert a proposal, static inspection, model assertion, or unexecuted test into a proven result.

## FINAL REPORT REQUIREMENTS

Begin with a concise verdict.

Report:

1. What was already present before this mission.
2. What was newly implemented.
3. What tests were actually executed and their exact results.
4. What was independently reproduced.
5. What remains unverified or not established.
6. Whether reviewer correlation was detected and how it was handled.
7. Whether hidden-answer access control was actually enforced and tested.
8. What the model comparison can and cannot establish.
9. Protected-file changes proposed but not applied.
10. Outstanding governance gaps and owner actions.
11. Exact evidence paths, line references, and artifact hashes.

Preserve the original model attempts and session evidence.

Do not claim the panel is production-ready, statistically independent, or objectively ranked unless the evidence actually establishes those claims.

## COMPLETION BOUNDARY

This mission does not authorize:

- Changes to protected panel files.
- Changes to `.opencode/**`, `AGENTS.md`, or `skills/**`.
- Credential or token operations.
- Host or Hyper-V operations.
- OAEP pilot execution.
- Git staging, commits, pushes, or history modification.

No commit or push.

The mission is complete only when the deliverables and their verification status are reported honestly. Unfinished work must remain explicitly unfinished.
