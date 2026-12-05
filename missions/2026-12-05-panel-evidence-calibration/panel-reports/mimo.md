## INDEPENDENTLY VERIFIED

- `citation_verifier.py:106-155`: resolution-only. Tests (`test_panel_evidence_citation_verifier.py`) cover all 7 mission negatives plus traversal/absolute/empty-file; `test_verifier_does_not_claim_semantic_support` (l.95-99) confirms no semantic field. PROVEN in current revision for *deterministic resolution only*.
- `correlation_tripwire.py:99-193`: warning-only, never rejects. All 6 mission cases have a matching test (l.34-106).
- `calibration_harness.py:55-66` honestly reports `os_enforced: False`, and `test_answer_key_access_is_not_os_hidden` (l.39-46) asserts the key *is* same-user readable. The fixture is correctly **not** called blind in the harness docstring.
- `safe_public_path` rejects traversal/absolute/private (l.30-43, tested).

## ATTEMPTED BREAKS

1. **Fixture is not blind even without the key.** `service.py:7,14`, `audit.py:7,13` carry literal `DEFECT C1..C4` comments; `incomplete.py:3-5` states its intended answer; `README.md` names the defect classes. A reviewer reads the answer from public files. No test forbids self-annotation.
2. **Refutation bypass.** `correlation_tripwire.py:175-185`: any `DISAGREEMENTS` line matching `_REFUTE_RE` sets `warning=False`, erasing accumulated near-identical/shared-claim warnings. One token ("disagree") in one report clears the trip-wire. Untested.
3. **Similarity blind spot.** l.137-146: `ratio ΓëÑ 0.90` with *different* citations never warns ΓÇö near-identical text with one differing citation passes.
4. **No repeated trials anywhere.** No trial loop, no N, no per-model execution, no scoring function. Sample size for any model comparison = 0.
5. **Thresholds untested**: 0.90/0.50, `ΓëÑ3` reviewers, `_meaningful` = 3 words ΓÇö all unparameterized and untested for false positives.

**Minimum additional tests before any model comparison:**
(a) leak test: assert no `DEFECT`/`C\d`/answer strings in `public/` ΓÇö or create an unlabeled holdout set;
(b) bypass tests for #2 and #3;
(c) threshold-sensitivity/FP tests on legitimately distinct and legitimately identical-with-different-evidence reports;
(d) a scoring function (unique/shared/miss/FP/unsupported) unit-tested on synthetic reviewer outputs, including clean-control scoring;
(e) determinism/replay test: same recorded outputs ΓåÆ same score, plus a manifest-hash pre/post evaluation check;
(f) ΓëÑ2 trials per fixture per model, with N reported and no significance claims.

## ASSUMPTIONS CHALLENGED

- "Hidden holdout fixtures" ΓÇö not established; boundary is metadata-only, and public files leak labels.
- That green tripwire tests imply detector validity ΓÇö they only prove the six hand-built cases; no FP rate measured.
- That a passing harness test shows enforcement ΓÇö `os.access(...) is True` proves the opposite, correctly.

## COULD NOT VERIFY

- `answer-key.json` contents (not read, per instruction) ΓÇö cannot confirm keys match `C1..C4`.
- Whether real panel prompts/tools can open `calibration/private/` (contract prompt-level mandate only; `tools/panel_dispatch_contract.py:33-39` prohibits reading protected data but no runtime enforcement tested here).
- Any actual test-run results: evidence logs exist but shell was permission-denied; test execution is HISTORICALLY CLAIMED.
- Model outputs, route/session evidence.

## DISAGREEMENTS

None with other reviewers. Advisory only; no model or independence claims made.