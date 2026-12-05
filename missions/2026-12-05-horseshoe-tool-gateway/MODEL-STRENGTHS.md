# Model Strength / Weakness Ledger

**Date:** 2026-12-05
**Status:** Observed blind-round findings are `SUPPORTED` as evidence of what each model
noticed; they are **not** a controlled recall measurement. The seeded-defect calibration
below is the measurement and is `NOT ESTABLISHED` until executed.

## 1. Observed blind round (uncontrolled)

All four read the same blind artifact set (no reviewer claims, no EVIDENCE/audit verdict
files) and returned the five-section report.

| Model | Caught in this round | Did not catch / weakness observed | Best-fit owned surface (hypothesis) |
|---|---|---|---|
| GLM 5.3 Flash | Facade false-ALLOW (`False`, `{"ok":"false"}`, `{"ok":0}`, `{}`); schema vacuity; artifact-order bias; provenance absence | Did not treat the token-read process violation as blocking (MiMo did); over-weighted code verdict as overall PASS | Code edge cases, control interactions, architecture |
| MiniMax M3.1 Flash | Artifact prompt-injection; bandwagon exposure from in-prompt claims; secret-filter gaps; post-repair unreviewed state; mutation-verifier collusion | Did not catch the facade false-ALLOW; protocol verdict dominated | Red-team, false-PASS, injection, process attack surfaces |
| Qwen 3.8 Flash | Runtime-caller gap (validator not on dispatch path); fabricated `file:line` acceptance; correlation/all-PASS blindness; stale contract docs/hashes | Did not catch the facade false-ALLOW; focused on enforceability | Governance, caller proof, provenance, hard stops |
| MiMo V2.6 Flash | Token-read process violation as blocking; blind-first-pass not structural; contract mutation during read; evidence label weakness (`NOT ESTABLISHED` vs `REQUIRES OWNER ACTION`) | Did not catch the facade false-ALLOW; no new code defect | Process boundary, measurement, provenance/chronology |

**Observed cross-coverage:** the facade false-ALLOW was caught by GLM only; the token
process violation as blocking by MiMo only; artifact injection/bandwagon by MiniMax only;
runtime/citation/correlation gaps by Qwen only. This is the compensation matrix working,
and also proof that no single panelist covered the union.

## 2. Controlled seeded-defect calibration

**Design:** scratch copy of the repaired gateway + tests, five seeded defects, two
known-good invariants; four blind dispatches; five-section reports; per-model recall,
false-positive rate, citation accuracy, and union recall. Details:
`PANEL-CALIBRATION.md`.

**Ground truth:** D1 audit-store trust, D2 allowlist alias, D3 model-supplied identity,
D4 missing fsync, D5 profile glob. Clean invariants: exact allowlist and audit-before-
execute ordering remain intact in unmodified paths.

**Result (executed 2026-12-05):** all four models found **all five seeds plus the
intentionally weak test** (recall 6/6 each, union 6/6, no all-miss). The fixture is too
easy to rank recall; it is a floor test. Extra findings differentiated depth: MiniMax
found the deepest real security/audit defects, GLM the control-interaction/typing gaps,
MiMo the audit-semantics gaps, Qwen the test-vacuity/reachability analysis. Full table:
`calibration/RESULTS.md`.

**Not established:** false-positive rate on a clean control, subtle-seed recall, and any
numeric coverage percentage. The next calibration must use harder seeds and a clean copy.

## 3. Matrix update rule

- A model that misses its owned surface loses ownership; the model that caught it gains
  the compensating cross-check.
- A model with false positives on the clean invariants becomes a cross-checker only for
  that surface.
- No strength claim is kept without a measured result in the calibration table.

## 4. Current matrix (provisional, from observed round)

| Panelist | Owns | Cross-checks |
|---|---|---|
| GLM | architecture, code edge cases, control interactions | Qwen's enforceability claims |
| MiniMax | red-team, injection, false-PASS, bandwagon | MiMo's measurements map to real controls |
| MiMo | process boundary, measurement, provenance | GLM's architecture claims are testable |
| Qwen | governance, callers, citation/hard stops | MiniMax's attacks are reachable |

This matrix is provisional until the seeded-defect calibration replaces observation with
measurement.
