# Evidence and Validation — Panel Evidence Mission

**Mission:** `missions/2026-12-05-panel-evidence-calibration/`
**Status:** implementation/tests within authorized directories; no protected file changed;
no commit.

## 1. Baseline preserved

- Branch `agent/s8-build-policy-v2`, HEAD `42c67e70a4f9f4049ec4f017be9497b98016f6f4`.
- Existing panel contract `tools/panel_dispatch_contract.py` and its test file were read,
  not modified; baseline test run: **60 passed** (`evidence/baseline-panel-tests.log`).
- Existing calibration fixture/results and panel session exports were preserved; this
  mission's new modules are separate.
- No `.opencode/**`, `AGENTS.md`, `skills/**`, token/credential, host/Hyper-V, Git staging,
  commit, push, reset, rebase, stash, or clean operation was performed.

## 2. Implemented plain-code helpers

| Artifact | Behavior | Tests |
|---|---|---|
| `citation_verifier.py` | Parses `path:line`, `path:start-end`, optional multi-word `#anchor`; resolves files/line ranges inside repo + optional roots; rejects absolute/`..`/missing/out-of-range/reversed/malformed; optional expected-hash/version and `require_hashes`; never claims semantic support | 17 passed (`evidence/citation-verifier-tests.log`) |
| `correlation_tripwire.py` | Emits warning only; four/no-notes PASS, near-identical text, shared unsupported claims; same conclusion with different files is not flagged; refutations recorded without erasing warnings; explicit verdict line only | 11 passed (`evidence/correlation-tests.log`) |
| `calibration_harness.py` + `calibration/public/` | Public manifest excludes private key; traversal/absolute rejected; interacting/multi-file defects; clean control; NOT_ESTABLISHED case; answer-key boundary test | 6 passed (`evidence/calibration-harness-tests.log`) |

Combined scoped run: **94 passed** (60 contract + 17 citation + 11 correlation + 6
harness), pytest exit 0 (`evidence/combined-panel-tests.log`). No model was executed in
these tests.

## 3. Deterministic vs semantic support

`verify_citations` establishes path/file/range/anchor/hash resolution only. It does not
establish that the cited text supports the claim. The test
`test_verifier_does_not_claim_semantic_support` asserts no `semantic_support` capability.
Semantic support remains an independent reviewer responsibility.

## 4. Panel participation and actual report checks

| Panelist | Requested route | Served model | Session | Outcome |
|---|---|---|---|---|
| GLM | `opencode-go/glm-5.3-flash` | `glm-5.3-flash` / `opencode-go` | `ses_db7b715a0ffeAKU8ovyO29HQ0h` | succeeded |
| MiniMax | `opencode-go/minimax-m3.1-flash` | `minimax-m3.1-flash` / `opencode-go` | `ses_db7b71599ffeqCh3YczHXaJedW` | succeeded |
| MiMo | `opencode-go/mimo-v2.6-flash` | `mimo-v2.6-flash` / `opencode-go` | `ses_db7b71593ffevd9ZdC6i0ytLHg` | succeeded |
| Qwen | `opencode-go/qwen3.8-flash` | `qwen3.8-flash` / `opencode-go` | `ses_db7b71582ffeJCRu957aHj01rS` | succeeded |

Local Qwen first attempt: `ses_db7bdd0bcffeu93R93Z0sU887Y`, `llamacpp/robs4b`; returned 8
proposed cases; preserved at `panel-sessions/qwen-first.json`. One case (four identical
PASS with the same citation should not trigger) conflicts with the mission’s unanimity
warning requirement; it is recorded as a disagreement, not adopted.

Actual panel reports were extracted to `panel-reports/` and checked:

- Citation resolution: GLM 9/9 valid parsed citations resolved but 5 malformed en-dash
  ranges; MiMo 8/8 resolved but 2 malformed comma-line lists; MiniMax 12/16 resolved (2
  malformed, example/out-of-range citations); Qwen 15/15 resolved, 0 malformed. This is
  citation-evidence quality on one report each, **not** a correctness ranking.
- Trip-wire: no warning; pairwise text similarity 0.018–0.044; no shared unsupported
  claims; MiniMax’s refutation recorded; reports had no explicit overall verdict line, so
  verdicts are `NOT_ESTABLISHED`. No statistical independence is claimed.
- Raw results: `evidence/panel-report-checks.json`, `evidence/panel-report-checks.log`;
  preserved session exports in `panel-sessions/`.

## 5. Harder calibration / hidden-answer boundary

- Public fixture: `calibration/public/` with interacting/multi-file defects, a clean
  control, and an incomplete-evidence case. Public files do not label their defects.
- Private answer key: `calibration/private/answer-key.json`.
- `calibration_harness.public_artifacts()` excludes `calibration/private/`; path traversal
  and absolute paths are rejected.
- Access-control test `test_answer_key_access_is_not_os_hidden` proves the opposite of
  hiding: same-user read access is true, `os_enforced=false`. **Therefore the fixture is
  NOT hidden/blind, no model evaluation was run on it, sample size is 0, and model
  comparison on the harder fixture is NOT ESTABLISHED.** An owner-created external
  evaluator/OS account is required.

## 6. Proposed protected-file changes (not applied)

- `patches/panel-contract-citation-integration.patch` — optional `repo_root` in
  `ingest_panel_report`; calls verifier; raises on unresolved citations. 1,295 bytes;
  SHA-256 `D7E57A5280166CCE8872DEF5FADDAA618742D89FDA3408533A7404D72C09E7AC`.
- `patches/panel-citation-verifier-new-module.patch` — companion new module for
  `tools/panel_citation_verifier.py`. 7,743 bytes; SHA-256
  `82F2ABD6B469CE0E61FDCDFE965C17EA1837CE52C072F58AA3A79155F8B68BCC`.
- Rationale/limits: `PROPOSED-PANEL-INTEGRATION.md`. The patch is unappliable/unsafe without
  the companion module and owner authorization; the existing 60 tests remain untouched.
- Correlation integration is proposed as a ledger/warning field, **not** a contract
  rejection; no code was changed.

## 7. What remains unverified

- Actual model performance on the harder hidden fixture (no OS boundary).
- Repeated trials, false-positive rates, sample-size statistics, model rankings/specialties.
- The proposed contract patch’s end-to-end test run (not applied; `git apply` is denied to
  this agent shell).
- Whether any real panel/reviewer workflow consumed the trip-wire; only synthetic and four
  preserved reports were checked.
- Semantic support of any citation; only deterministic resolution was checked.

## 8. Labels

- PROVEN: verifier/trip-wire/harness behaviors and tests (94 passed); baseline 60 passed;
  panel served identities; answer key is same-user readable (not hidden); citation
  resolution results on the four reports.
- SUPPORTED: the proposed integration shape; the access-control design requiring an
  external evaluator; the F2-style host boundary as a future direction.
- NOT ESTABLISHED: hidden/blind calibration, repeated trials, model performance/ranking,
  semantic support, integration patch execution.
- GOVERNANCE GAP: no OS boundary protects the answer key; no runtime enforcement of the
  verifier/trip-wire; no correlation warning persistence.
- REQUIRES OWNER ACTION: authorize protected contract changes/copy module; create an
  external evaluator/account boundary; approve calibration trials; decide commit (none).
