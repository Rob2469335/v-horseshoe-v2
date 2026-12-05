# Panel Evidence and Calibration — Final Report

**Verdict:** **IMPLEMENTED AND TESTED — HIDDEN CALIBRATION NOT ESTABLISHED; PROTECTED
INTEGRATION PROPOSED, NOT APPLIED.**

The deterministic citation verifier, correlation trip-wire, and harder-calibration harness
are implemented and pass **94 tests** (60 existing contract + 34 new). The answer-key
boundary is **not** enforced: the same user can read it, so no blind/hidden model
comparison is claimed. Protected panel files were read but not modified; integration is
provided as separate patches for owner authorization. No commit/push.

## 1. What was already present

- `tools/panel_dispatch_contract.py` and **60 passing contract tests**: exact four routes,
  blind/refutation stages, five-section reports, artifact/hash checks, reconciliation.
- Existing five-seed calibration and panel session exports; floor test only (all four found
  the seeds; no clean control/repeats/independent scoring).
- Prior panel reports/session IDs and local Qwen attempts preserved.

## 2. What was newly implemented

- `citation_verifier.py`: deterministic `path:line`, `path:start-end`, optional multi-word
  `#anchor`; root/repo containment; missing/absolute/traversal/reversed/out-of-range/
  malformed rejection; optional expected-hash and `require_hashes`; additional explicit
  search roots. It does **not** establish semantic support.
- `correlation_tripwire.py`: warning-only heuristic for no-notes unanimity, near-identical
  text, shared unsupported claims; different-file evidence is distinguished; refutations
  are recorded without erasing warnings; explicit overall verdict required.
- `calibration_harness.py` + `calibration/public/` + `calibration/private/answer-key.json`:
  interacting/multi-file defects, clean control, NOT_ESTABLISHED case; public manifest
  excludes private; traversal rejected.
- `tests/test_panel_evidence_citation_verifier.py` (17), `tests/test_panel_correlation_tripwire.py`
  (11), `tests/test_panel_calibration_harness.py` (6).

## 3. Tests actually executed

```text
pytest tests/test_panel_dispatch_contract.py tests/test_panel_evidence_citation_verifier.py \
  tests/test_panel_correlation_tripwire.py tests/test_panel_calibration_harness.py -q -p no:cacheprovider
# 94 passed, 3 warnings ; exit 0
```

Per-file: contract 60; citation 17; correlation 11; harness 6. Logs:
`evidence/baseline-panel-tests.log`, `evidence/citation-verifier-tests.log`,
`evidence/correlation-tests.log`, `evidence/calibration-harness-tests.log`,
`evidence/combined-panel-tests.log`.

## 4. Panel participation and actual report checks

All four exact routes served the requested models and succeeded:

| Panelist | Served | Session |
|---|---|---|
| GLM | `opencode-go/glm-5.3-flash` | `ses_db7b715a0ffeAKU8ovyO29HQ0h` |
| MiniMax | `opencode-go/minimax-m3.1-flash` | `ses_db7b71599ffeqCh3YczHXaJedW` |
| MiMo | `opencode-go/mimo-v2.6-flash` | `ses_db7b71593ffevd9ZdC6i0ytLHg` |
| Qwen | `opencode-go/qwen3.8-flash` | `ses_db7b71582ffeJCRu957aHj01rS` |

Local Qwen first attempt (`ses_db7bdd0bcffeu93R93Z0sU887Y`, `llamacpp/robs4b`) returned 8
proposed cases; preserved. Its claim that four identical PASS reports with the same
citation should not warn conflicts with the mission’s unanimity requirement; recorded as a
disagreement, not adopted.

Actual reports were checked with the new tools:

- Citation resolution: GLM 9/9 parsed resolved, 5 malformed en-dash ranges; MiMo 8/8
  resolved, 2 malformed comma lists; MiniMax 12/16 resolved, 2 malformed and unresolved
  example/out-of-range citations; Qwen 15/15 resolved, 0 malformed. This is citation
  evidence quality on one report each, not a correctness ranking.
- Correlation: **no warning**; pairwise similarity 0.018–0.044; no shared unsupported
  claims; MiniMax refutation recorded. Reports lack explicit overall verdict lines, so
  verdicts are NOT_ESTABLISHED. No statistical independence is claimed.

## 5. Hidden calibration / model comparison

- Access test: `calibration_harness.access_control_status()` and
  `test_answer_key_access_is_not_os_hidden` prove the answer key **is readable by the same
  user** (`os_enforced: false`). It is not hidden/blind.
- No model was evaluated on the harder fixture; sample size 0. Model comparison on that
  fixture is **NOT ESTABLISHED**.
- Existing five-seed floor test remains a floor test; no model specialty/ranking is
  assigned.
- Citation-resolution differences above are one-sample evidence-quality observations, not
  a performance ranking.

## 6. Protected-file proposals (not applied)

- `patches/panel-contract-citation-integration.patch` — optional `repo_root` in
  `ingest_panel_report`; verifies citations; raises on unresolved. SHA-256
  `D7E57A5280166CCE8872DEF5FADDAA618742D89FDA3408533A7404D72C09E7AC`.
- `patches/panel-citation-verifier-new-module.patch` — companion module copy; SHA-256
  `82F2ABD6B469CE0E61FDCDFE965C17EA1837CE52C072F58AA3A79155F8B68BCC`.
- Rationale/limits: `PROPOSED-PANEL-INTEGRATION.md`. The contract and its tests were not
  modified; existing 60 tests untouched. Correlation remains a proposed ledger warning,
  not a contract rejection. `git apply --check`/application was not performed.

## 7. What remains unverified

- Hidden/blind calibration and model performance under it; repeated trials; false-positive
  rates; statistical claims.
- Semantic support of citations (only resolution is verified).
- End-to-end application of the proposed contract patches (not applied; shell does not
  permit `git apply` here).
- Real reviewer-workflow correlation warning persistence; only synthetic and four preserved
  reports were checked.
- Protected-file changes; none were made.

## 8. Governance gaps / owner actions

- **GOVERNANCE GAP:** answer key is same-user readable; no OS/evaluator boundary.
- **GOVERNANCE GAP:** verifier/trip-wire are not on the runtime panel path; integration is
  proposed only.
- **REQUIRES OWNER ACTION:** authorize copying `citation_verifier.py` to `tools/`, the
  contract patch, and correlation ledger field; create an external evaluator/account
  boundary; approve repeated calibration trials; decide commit (none).
- **NOT ESTABLISHED:** any claim of statistical independence, model superiority/specialty,
  or production readiness.

## 9. Evidence and hashes

Full table: `missions/2026-12-05-panel-evidence-calibration/ARTIFACT-HASHES.md`.
Key artifacts: `citation_verifier.py`, `correlation_tripwire.py`,
`calibration_harness.py`, the three test files, public fixture, private answer key, panel
session exports/reports, evidence logs, and the two proposed patches. No commit/push.
