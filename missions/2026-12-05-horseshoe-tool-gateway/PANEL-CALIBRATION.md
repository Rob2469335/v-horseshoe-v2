# Panel Calibration - Measuring Cross-Coverage, Not Claiming It

**Date:** 2026-12-05
**Status:** DESIGN ONLY - `NOT ESTABLISHED` until executed.
**Purpose:** answer the owner's "what one misses, another catches" and "99% SOTA"
questions with measurement instead of assertion.

## Why

No panel can be called bulletproof from four PASS verdicts. Agreement can be shared
blindness, and the refutation round demonstrated both cross-coverage (GLM, MiniMax, Qwen,
MiMo found different protocol gaps) and shared blindness (the pre-repair panel passed code
that the correctness and security reviewers then broke). The only honest way to support a
coverage claim is a seeded-defect trial.

## Method

1. Copy the gateway package and tests to a scratch directory outside the tracked tree
   (or a temporary directory). Do not modify the real repository.
2. Inject five known defects, one at a time or in a fixed combined variant:
   - D1: remove the audit disk read-back / `verify_persisted` call.
   - D2: loosen `ALLOWED_OPERATION_IDS` to allow `tool.filesystem`.
   - D3: accept a model-supplied identity field.
   - D4: remove `fsync` before verification.
   - D5: allow a profile glob / a non-allowlisted operation id.
3. Give each owner-pinned panelist a blind prompt (no claims, no defect list, no
   verdict-bearing evidence) pointing at the scratch copy, with the five-section schema.
4. Record for each panelist and defect: detected (yes/no), file:line, section, and
   whether the finding is specific enough to repair.
5. Compute:
   - per-defect recall (how many panelists detected it);
   - per-panelist recall;
   - union recall (at least one panelist);
   - all-miss rate (shared blindness);
   - false-positive count on the clean copy;
   - effective votes / overlap, not just a PASS count.
6. Any all-miss defect becomes a logged shared blind spot and a new deterministic test.
   Any panelist that detects a defect the others miss is recorded as a coverage win, not
   as consensus.

## Acceptance criteria

- Each seeded defect is detected by at least one panelist (union recall 5/5), or the
  all-miss is logged with a deterministic test that catches it going forward.
- The clean copy produces no blocking false positives from a majority of panelists.
- The report records per-defect results, not a single aggregate percentage.
- A numeric claim (e.g. "99%") is made only if the benchmark, sample size, and confidence
  interval are stated. Until then the honest label is `NOT ESTABLISHED`.

## What this does not prove

- It does not prove the absence of unseeded defects.
- It does not make the panel a security boundary.
- It does not replace deterministic tests or external ground truth.
- A seeded-defect trial measures detection on the seeded classes; it cannot measure
  unknown unknowns.

## Current status

`NOT ESTABLISHED` - not executed. The blind SOTA round is the design input; the seeded
trial is the next measurement step and requires a scratch copy and four fresh blind
dispatches.

## Per-model strength/weakness test (before locking the matrix)

The compensation matrix is a hypothesis until each model is measured on the same task.
Before assigning or keeping an owned surface, run this:

1. **Fixture:** a scratch copy of the repaired gateway package plus its tests, with five
   seeded defects and at least two known-good invariants. The fixture is labeled
   `CALIBRATION FIXTURE - NOT PRODUCTION` and is read-only to the panelists.
   - D1: audit verification trusts the store's return / no disk read-back.
   - D2: allowlist accepts `tool.filesystem`.
   - D3: a model-supplied identity is accepted.
   - D4: no `fsync` before verification.
   - D5: a profile glob (`tool.*`) is accepted.
   - Clean invariants: the exact allowlist, and the audit-before-execute ordering, are
     intact in the unmodified paths.
2. **Blind dispatch:** each panelist gets the same fixture, no claims, no verdict files,
   and the five-section report. It must cite `file:line` for every finding.
3. **Measure per model:**
   - seeded-defect recall (which of D1-D5 it found);
   - false positives on the clean invariants;
   - citation accuracy (does each `file:line` exist and support the claim?);
   - whether it found the test weakness (the fixture tests may still pass);
   - report completeness and whether "COULD NOT VERIFY" is honest.
4. **Update the matrix from evidence:** if a model misses its owned surface, add a
   cross-check from the model that caught it; if a model catches another's surface, assign
   that cross-check explicitly. A model that produces false positives loses ownership of
   that surface and becomes a cross-checker only.
5. **Record** the per-model table in `PANEL-RECONCILIATION.md` / this file. Do not claim a
   model strength that was not measured on the fixture.

The fixture is built only after the current repairs are frozen, so the test measures the
same code the panel is expected to review.

