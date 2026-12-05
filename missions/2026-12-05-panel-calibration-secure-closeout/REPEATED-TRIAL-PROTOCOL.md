# Repeated-Trial Calibration Protocol

**Status:** protocol only. **No model evaluation was run.** The hidden-answer boundary is
not established, so hidden-fixture trials are blocked (`NOT ESTABLISHED — REQUIRES OWNER
ACTION`).

## Design (proposed, not executed)

- 10 controlled fixture seeds.
- 6 interacting or multi-file defect scenarios.
- 2 clean controls (no defect).
- 2 `NOT_ESTABLISHED` scenarios.
- 3 repeated runs per model per fixture.
- 4 configured panel models.
- **120 planned evaluations**, assuming exact routes remain available.

Any revision must be documented with the reason; these numbers are proposed, not results.

## Fixture/seed matrix

Each fixture has: `fixture_id`, version, hash, defect classes, clean/NOT_ESTABLISHED
status, and expected finding IDs in the private answer key. The public copy contains no
defect labels or answer markers. The evaluator key lives behind the owner-verified ACL
boundary; until then, the fixture is **not blind**.

| Seed | Class | Expected |
|---|---|---|
| S01 | multi-file authorization/audit interaction | defects |
| S02 | path confinement + profile scope | defects |
| S03 | stale registration + classification | defects |
| S04 | audit durability + false ALLOW | defects |
| S05 | identity/authorization mismatch | defects |
| S06 | test-vacuity + generated property gap | defects |
| S07 | clean control | no defect |
| S08 | clean control | no defect |
| S09 | incomplete evidence | NOT_ESTABLISHED |
| S10 | ambiguous/insufficient evidence | NOT_ESTABLISHED |

## Trial controls

- Fixed prompt/evaluation instructions per fixture; same artifact manifest hash.
- Exact route availability checked before every dispatch; requested vs served model record.
- Session ID and trial number recorded; failed/refused attempts preserved, not replaced.
- Randomized/counterbalanced order across model/fixture; record order.
- Access-control verification before the first hidden trial and after any ACL change.
- Answer-key version/hash recorded; evaluator audit row per submission.
- Reviewer output preserved as files with SHA-256.
- Scoring rules fixed in advance: correct defect IDs, false positives, misses, citation
  resolution, semantic-support leads, NOT_ESTABLISHED correctness.
- No silent model substitution; an unavailable route is reported, not replaced.

## Metrics

Per model/fixture/run and aggregated:

- Unique valid findings, shared valid findings, shared misses.
- False positives and unsupported claims.
- Citation-resolution quality (parsed/resolved/malformed).
- Semantic-support review outcomes (leads only; never proof).
- Correct NOT_ESTABLISHED responses.
- Reproducibility across repeated runs.
- Clean-control specificity.

## Statistical reporting

- Report run-level and fixture-level proportions.
- Use Wilson intervals for proportions; do not treat repeated runs on the same fixture as
  independent seeds.
- Report N (fixtures, runs, route failures) and missing data.
- No significance/model-superiority/specialty claim without adequate evidence.
- Repeated identical findings are not independent discoveries unless their evidence and
  provenance support that.

## Preconditions / blockers

- Evaluator Windows identity/ACL boundary must be established and the four identity tests
  must pass; otherwise hidden trials are blocked.
- Current public fixture is same-user readable and must not be called hidden/blind.
- No model was run in this mission; no 120-evaluation claim is made.
- Owner must approve the protocol, fixture set, evaluator account, and trial window.
