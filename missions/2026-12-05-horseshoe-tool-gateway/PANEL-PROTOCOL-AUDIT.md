# Panel Protocol Audit - Independent Justification, Not Consensus

**Mission:** `missions/2026-12-05-horseshoe-tool-gateway/`
**Date:** 2026-12-05
**Trigger:** Owner direction that the four-model panel must inspect the actual
implementation, tests, and mission; must look for ways the other reviewers could be
wrong; and must audit the whole chain, not just the code.

## 1. Proposal audited

The owner's proposed review stack:

1. Qwen makes the first attempt and preserves the original work.
2. DeepSeek orchestrates, researches, implements, and repairs.
3. The four owner-pinned Go panel members independently inspect the actual files.
4. The correctness reviewer checks functional correctness and evidence support.
5. The security reviewer independently challenges security boundaries and failure modes.
6. Deterministic tests verify behavior.

Panel members must report five things: what they independently verified, what they tried
to break, what assumptions they challenged, what they could not verify, and any
disagreement with another reviewer. The claimed advantage is not four models agreeing; it
is four models having to justify their conclusions independently.

## 2. Audit of what was actually enforced before this change

| Control | Status before | Evidence |
|---|---|---|
| Exact four owner-pinned routes, no substitution | Enforced by instruction and availability check | `AGENTS.md` 3.7.7; `skills/availability-first-panel/SKILL.md` |
| Full repository read, not packet-only | Added earlier in this session, after the owner correction | `AGENTS.md` 3.7.7; `tools/panel_dispatch_contract.py` |
| Secret/protected-path exclusions | Enforced by contract builder | `tools/panel_dispatch_contract.py` |
| Five-field panel report | **Not enforced** | panel reports had verified/non-blocking/unread notes but no required schema |
| Explicit refutation of other reviewers | **Not enforced** | panelists were asked to assess, not to attack reviewer claims |
| Whole-chain audit (process, authorization, token handling) | **Not enforced** | the token-read violation was found by the correctness reviewer, not the panel |
| Qwen-first attempt preservation | Practiced in this mission, not codified | local Qwen attempted the first design; output recorded in `PANEL-PACKET.md` |
| Deterministic tests as final authority | Already required | mission + `AGENTS.md` 3.7.3/3.10 |

**Audit conclusion:** the proposal is sound and materially stronger than the previous
panel protocol, but it was mostly unenforced convention. The token finding proves the
gap: the implementation was green and the panel passed the code, while the research
process had read `data/.swarm_api_token`. A code-only panel could not catch that.

## 3. What is now enforced

### 3.1 Standing rules

`AGENTS.md` 3.7.7 now states:

- local Qwen first attempt, preserved; orchestrator researches/implements/repairs; four
  panelists inspect actual files; correctness and security reviewers challenge
  independently; deterministic tests verify behavior; no layer substitutes for another;
- panel reports require the five sections;
- panelists audit mission, addendum, research, evidence, tests, reviewer claims, and
  secret/token boundaries, not only code;
- panelists must try to refute the correctness reviewer, the security reviewer, and each
  other, with evidence rather than deference.

`skills/availability-first-panel/SKILL.md` carries the same checklist for repeatable use.

### 3.2 Executable contract

`tools/panel_dispatch_contract.py` now:

- keeps the exact four routes and rejects substitution;
- requires the full-read, whole-chain, and cross-review mandates;
- accepts prior reviewer/panel claims as explicit "claims to challenge";
- requires the five report section headings in the prompt;
- provides `validate_panel_report(text)`, which fails closed when any section is missing;
- rejects secret/credential/protected artifact paths.

`tests/test_panel_dispatch_contract.py` proves the prompt contains every mandate and
section, that prior claims are included, and that a report missing any one of the five
sections is rejected. Structural validation is not semantic proof: a report can contain
the heading and little substance, so the orchestrator must still read it and record its
own reconciliation.

### 3.3 Applied to this mission

The four full-read panelists (GLM, MiniMax, MiMo, Qwen) inspected the actual files and
returned PASS with file:line evidence and non-blocking notes. Their reports predate the
five-section schema; they are recorded as pre-contract opinions, not as schema-compliant
reports. The strengthened schema is applied to the post-repair challenge round, with the
correctness and security reviewer claims supplied for refutation.

## 4. Honest limits

- **The panel is advisory.** Deterministic tests and the independent reviewers remain the
  authority; four model opinions cannot prove absence of defects.
- **Independence is hard.** The panelists share the same repository state and often the
  same evidence paths. A fresh session reduces anchoring but not shared model-family bias.
- **Structural schema is not semantic proof.** `validate_panel_report` now requires the
  five headings, file:line citations in the verified/attempted-break sections, and every
  named artifact to appear; it still cannot prove the cited line supports the claim. The
  orchestrator must judge content.
- **No runtime forcing — `GOVERNANCE GAP`.** The OpenCode harness does not force every
  dispatch through `build_panel_prompt`; the contract is a generator/CI gate plus an
  ingest validator, not a runtime interceptor. Compliance is a documented orchestration
  control. A future owner-wired dispatch gate is required before claiming enforcement.
- **Agreement is weak evidence.** A PASS from all four panelists is not proof; the useful
  signal is whether each attempted a refutation and what it could not verify.
- **The process finding remains owner action.** Correcting the panel protocol does not
  undo the token read. Owner review/rotation of the token remains required.

## 5. Enforcement map

| Requirement | Mechanism | Test / evidence |
|---|---|---|
| Four exact panel models | route allowlist in contract | `test_contract_roster_is_exactly_the_owner_pinned_four` |
| Full read, not packet | mandate in generated prompt | `test_each_pinned_route_gets_the_full_read_mandate` |
| Secrets excluded | artifact allowlist/validation | `test_secret_artifact_is_rejected`, `test_validate_artifacts_rejects_secret_or_protected` |
| Whole-chain audit | mandate in prompt | `test_prompt_contains_chain_audit_cross_review_and_report_sections` |
| Refute other reviewers | claims-to-challenge section | same test |
| Blind first pass | `stage="blind"` rejects claims and verdict files | `test_blind_stage_rejects_reviewer_claims`, `test_blind_stage_rejects_verdict_bearing_artifacts`, `test_blind_prompt_has_no_claims_section_and_forbids_verdicts` |
| Five-field report with substance | report validator + citation floor | `test_validate_panel_report_rejects_each_missing_section`, `test_validate_panel_report_rejects_heading_only_report`, `test_validate_panel_report_requires_citation_in_attempted_breaks` |
| No substitution | unknown route rejected | `test_unknown_route_is_rejected_not_substituted` |
| Provenance | round record + hashes | `test_ingest_panel_report_returns_provenance_record`, `test_ingest_panel_report_rejects_mismatched_expected_hash` |
| Artifact hygiene | allowlist + code/test requirement | `test_validate_artifacts_accepts_code_and_test`, `test_validate_artifacts_requires_code` |
| Deterministic verification | gateway/contract test suites | `EVIDENCE.md` §9.9 |
| Runtime dispatch interceptor | **not implemented — `GOVERNANCE GAP`** | no caller on the OpenCode subagent path |

## 6. Residual gaps

- The five-section schema is enforced for prompts and reports produced through the
  contract; an ad-hoc prompt outside the helper is a process deviation, detectable only by
  review.
- Local Qwen availability is not guaranteed; when unavailable, record the unavailability
  rather than substituting.
- Reviewer independence is role-based, not OS-separated; a compromised host can subvert
  any of these controls.
- The token-read compliance finding remains **REQUIRES OWNER ACTION** (review/rotation),
  not resolved by this protocol.

## 7. Research input (free researcher, public material only)

A free researcher was dispatched on 2026-12-05 to ask whether the panel can be made
"bulletproof." Session `ses_db8362135ffehrEbLuBJ4xTk20`; agent route
`openrouter/nvidia/nemotron-3.5-lightning:free` (present in the live catalogue, models
exit 0). The agent has no web tool. Its citations come from training memory and were not
independently verified; they are **NOT ESTABLISHED** as sources and are not used to
justify any control.

Accepted qualitatively (consistent with the failure this mission already observed):

- **No panel is bulletproof.** Shared pretraining data creates systematic, correlated
  blind spots; agreement among panelists can be evidence of shared blindness, not
  correctness. Specific numeric claims and citations from the free run are not adopted.
- **Diversity is not independence.** Different model families may still share training
  data, tokenizers, evaluation patterns, and framing. Independence is a property of the
  process and evidence, not of the roster alone.
- **Blind first pass matters.** A panelist should form its own view from the artifacts
  before seeing reviewer claims; otherwise the review measures anchoring.
- **Structured reports and disagreement preservation matter.** The five-section schema
  forces an explicit "could not verify" and "disagreements" field instead of a consensus
  summary.
- **Deterministic tests and external ground truth are the hard layer.** Panel opinions
  are advisory; tests and independently reproduced commands remain authoritative.
- **Provenance matters.** Record requested route, served route, session id, prompt hash,
  and report hash; without that, a panel verdict is not auditable.

Rejected or not adopted:

- Specific paper titles, percentages, confidence figures, and model-architecture examples
  supplied from training memory are **NOT ESTABLISHED** and are not cited as proof.
- The researcher's suggested replacement model families do not apply. The owner-pinned
  four Go routes remain controlling; no substitution.

Design change from this input: the panel contract now requires an independent first pass
before reviewer claims are considered, and `AGENTS.md` 3.7.7 plus the skill forbid
describing the panel as "bulletproof" or as proof of absence. The strongest honest claim
is **defense-in-depth with independent justification, verified by deterministic tests** —
not a guarantee that no defect remains.
