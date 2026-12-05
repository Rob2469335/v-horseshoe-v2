# Proposed Panel Integration (Not Applied)

**Status:** proposal only. `tools/panel_dispatch_contract.py` and its 60 tests were **not
modified**. The patch targets a protected panel file and requires owner authorization.

## 1. Citation resolution integration

- Patch: `patches/panel-contract-citation-integration.patch`
- SHA-256: `D7E57A5280166CCE8872DEF5FADDAA618742D89FDA3408533A7404D72C09E7AC`
- Companion new-module patch:
  `patches/panel-citation-verifier-new-module.patch`
  (7,743 bytes; SHA-256
  `82F2ABD6B469CE0E61FDCDFE965C17EA1837CE52C072F58AA3A79155F8B68BCC`).
- Target: `tools/panel_dispatch_contract.py:22` (import) and `:396-425`
  (`ingest_panel_report`).
- Behavior: adds optional `repo_root`; when supplied, calls
  `verify_citations(report_text, repo_root)` and raises `ValueError` on unresolved
  citations. Existing callers without `repo_root` are unchanged.
- Prerequisite: add `tools/panel_citation_verifier.py` (copy/adapt
  `missions/2026-12-05-panel-evidence-calibration/citation_verifier.py`). This is a new
  production module, not created in this mission.
- Tests required before merge:
  - fabricated/out-of-range/missing/reversed/malformed citations fail ingestion;
  - stale/wrong-version hashes fail;
  - a resolved citation still does **not** establish semantic support;
  - existing 60 contract tests remain green.
- `git apply --check` was **not run** by the agent: the shell denies `git apply` in this
  session. Owner command:
  `git apply --check missions\2026-12-05-panel-evidence-calibration\patches\panel-contract-citation-integration.patch`
  (the patch will also need the new module before import succeeds).

## 2. Correlation trip-wire integration (separate proposal, no patch)

- Do **not** add textual correlation detection to the contract's validator as a rejection
  rule. Run `detect_correlation` over the four preserved reports at ingest/ledger time and
  store a warning field; the warning routes reports to review.
- Test: four identical no-notes PASS → WARN; near-identical wording → WARN; shared
  unsupported claims → WARN; same conclusion with different citations → NO_WARNING;
  refutation → recorded, not consensus; different conclusions with independent evidence →
  NO_WARNING.
- This requires an owner-approved API/record change; no code was changed.

## 3. Calibration boundary proposal

- The answer key is same-user-readable in this workspace; the calibration is **not blind**
  and no model comparison is claimed.
- Proposed owner action: place the answer key/evaluator in a separate OS account or
  external evaluator boundary; test a negative read from the reviewer account. Until then,
  the fixture is a public design artifact, not a blind benchmark.

## 4. Authorization

- Owner must authorize copying the verifier into `tools/`, modifying
  `tools/panel_dispatch_contract.py`, adding tests, and any ledger/record field for
  correlation warnings.
- No changes to `.opencode/**`, `AGENTS.md`, or `skills/**` are proposed by this patch.
