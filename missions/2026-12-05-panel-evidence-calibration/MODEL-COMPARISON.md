# Model Comparison — Evidence-Backed Limits

**Status:** no ranking or specialty claim. Samples are tiny; the harder calibration was not
run because the answer-key boundary is not OS-enforced.

## 1. Existing five-seed floor test (prior evidence)

All four exact routes returned reports and each reported all five seeded defects plus the
weak test (6/6 each; union 6/6). No clean control, no repeated trials, no independent
scoring. This is a floor test, not a comparison or ranking. Source:
`missions/2026-12-05-horseshoe-tool-gateway/calibration/RESULTS.md` and preserved session
exports.

## 2. Current panel reports — citation-resolution quality

The new verifier was run against the preserved reports from this mission (one report per
model; session exports in `panel-sessions/`; reports in `panel-reports/`). This measures
**citation syntax/resolution**, not correctness.

| Model | Parsed citations | Resolved | Malformed | Report ok | Notes |
|---|---:|---:|---:|---|---|
| GLM | 9 | 9 | 5 | No | Unicode en-dash ranges (`:55–66`) not matched by ASCII syntax |
| MiniMax | 16 | 12 | 2 | No | Includes example `a.py` citations and one out-of-range README line |
| MiMo | 8 | 8 | 2 | No | Comma-separated line lists (`:7,14`) are malformed |
| Qwen | 15 | 15 | 0 | Yes | All parsed citations resolved |

Interpretation limits:

- One report per model; no repeated trials.
- A malformed citation is an evidence-quality defect, not proof the claim is false.
- Resolved citations do not prove semantic support.
- GLM/MiMo's valid citations resolved; their report-level `ok` is false only because of
  malformed syntax. MiniMax had unresolved example/out-of-range citations.
- No ranking or superiority is established.

## 3. Correlation trip-wire on the actual reports

`evidence/panel-report-checks.json`:

- Warning: **false**
- Pairwise text similarity: 0.018–0.044 (very low)
- Shared unsupported claims: none
- Refutation/challenge recorded: MiniMax (it returned FAIL on the design)
- Independent-pair classification: none (reports have no explicit overall verdict line;
  the tripwire treats verdict as NOT_ESTABLISHED rather than guessing)

This does **not** establish statistical independence. It records that the heuristic found
no suspicious agreement in this one sample. No repeated reports/trials, no false-positive
rate.

## 4. Harder calibration and hidden-answer boundary

- Fixture: `calibration/public/` (interacting/multi-file defects, clean control,
  NOT_ESTABLISHED case) with private `calibration/private/answer-key.json`.
- Access test: the answer key is readable by the same user (`os_enforced: false`); no
  separate evaluator account or OS boundary exists.
- Therefore the fixture is **not hidden/blind**, no model was run on it, and model
  comparison on the harder fixture is **NOT ESTABLISHED** (sample size 0).

## 5. What can and cannot be said

Can be said:
- The exact four models participated; served identities match requested routes.
- Citation verifier resolves mission/repo citations and rejects malformed/out-of-range
  syntax as tested.
- Qwen's one report had fully resolving citations; GLM/MiMo/MiniMax had malformed or
  unresolved syntax in this sample.
- No correlation warning was emitted for these four reports.

Cannot be said:
- Any model is better at finding defects overall.
- Any model is statistically independent or specialized.
- The panel is production-ready or hidden-calibration validated.
- Repeated identical findings are independent discoveries.
