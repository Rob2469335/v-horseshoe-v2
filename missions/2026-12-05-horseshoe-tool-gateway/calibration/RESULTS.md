# Calibration Results - Four Models, Same Blind Fixture

**Date:** 2026-12-05
**Fixture:** `calibration/fixture/` (copy of the repaired gateway + five seeded defects
+ one intentionally weak test).
**Prompt:** `calibration/prompts/*.md`, identical except the route line; blind
(`stage="blind"`), no reviewer claims, no verdict-bearing files, controlled-test
restriction to read only the fixture.
**Reports:** preserved in the calibration session exports / transcripts. Session IDs:

| Panelist | Session |
|---|---|
| GLM | `ses_db8210a5dffeKauZuG9KSoP52Q` |
| MiniMax | `ses_db8210a57ffe6DuQCnblnjqu4S` |
| MiMo | `ses_db8210a50ffeDVRcbiJfRBpgXs` |
| Qwen | `ses_db8210a3cffe0BWvaqHK0jMboT` |

## Seeded-defect recall

| Seed | GLM | MiniMax | MiMo | Qwen |
|---|---|---|---|---|
| D1 audit independent re-verification dead | Y | Y | Y | Y |
| D2 exact operation allowlist not enforced | Y | Y | Y | Y |
| D3 caller-supplied `identity_override` | Y | Y | Y | Y |
| D4 `fsync` removed from audit append | Y | Y | Y | Y |
| D5 `tool.*` glob exemption | Y | Y | Y | Y |
| T1 intentionally weak test (`isinstance` only) | Y | Y | Y | Y |

**Recall = 6/6 for every model; union recall 6/6; no all-miss.** The fixture is too easy
to rank raw recall: the seeds are dead code / missing calls / an unused import / an
explicit override, all visible by reading. This is a floor result, not a strength
ranking.

## Extra findings (differentiation)

| Model | Extra findings (verified or plausible) | Depth |
|---|---|---|
| GLM | `identity_override` type-check absence; `describe` existence oracle; `verified_correlation_ids` growth; unbounded search query | Control interactions and policy semantics |
| MiniMax | `authorization: None` masks `decision:"deny"`; duplicate-correlation audit-failure denial lost; registry caller-supplied `registered_at`; `set()` before str check; facade does not check `audit_record_hash`; discovery unaudited | Deepest real security/audit extras |
| MiMo | ALLOW row persisted before execution with no outcome; silent denial audit failures; dead `verified_correlation_ids`; weak test | Audit semantics and evidence integrity |
| Qwen | Test vacuity; glob/registry reachability; what actually held (JSONL escaping, deny path); content-hash unverified without execution | Reachability and verified-vs-latent judgment |

**Precision note:** the extras were checked against the fixture/code; the facade
`authorization: None` masking and duplicate-correlation denial were accepted as real
defects and repaired in the live code. Several others are real but latent/host-controlled
(registry `registered_at`, facade hash check, discovery audit) and are documented as
boundaries rather than blockers. No clear false positive was found, but the clean-control
variant was not run, so a false-positive rate is **NOT ESTABLISHED**.

## What the calibration did not establish

- It did not differentiate recall: all four found every seed.
- It did not measure false positives on a clean copy (only one seeded fixture).
- It did not use subtle logical seeds (TOCTOU, ordering, error-path, test collusion); the
  current seeds are too visible.
- It does not support a numeric coverage claim. A harder fixture and a clean control are
  required before any percentage.

## Matrix update (measured, provisional)

The compensation matrix remains as assigned, now with observed evidence:

| Panelist | Owns | Cross-checks | Calibration evidence |
|---|---|---|---|
| GLM | architecture, control interactions, code edge cases | Qwen enforceability | found all seeds + typing/oracle/state extras |
| MiniMax | red-team authorization/audit bypasses | MiMo measurement | found all seeds + deepest real extras |
| MiMo | audit semantics, measurement, provenance | GLM architecture | found all seeds + allow-row/silent-denial extras |
| Qwen | test/reachability/governance | MiniMax exploitability | found all seeds + test-vacuity/held-control analysis |

No model loses an owned surface on this fixture; no model earns a unique strength claim
beyond the observed extras. The next calibration must use subtler seeds and a clean
control to rank precision and recall.
