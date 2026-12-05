## INDEPENDENTLY VERIFIED
- `tools/panel_dispatch_contract.py:100` `_FILE_LINE_RE` requires only citation *shape*; `validate_panel_report` (line 332) never resolves paths ΓÇö so fabricated-but-well-formed citations pass today. `citation_verifier.py:158` fills exactly this gap without duplicating contract validation.
- Mission write-scope (`MISSION.md:41-47`) is `missions/ΓÇª` + `tests/` only; `tools/panel_dispatch_contract.py` is protected (`MISSION.md:225`). Therefore **nothing** can be wired into the contract without authorization; the only authorized integration vehicle is the existing `patches/panel-contract-citation-integration.patch`.
- That patch is backward-compatible in signature (`repo_root=None` default; legacy callers unchanged), which is what preserves the 60 contract tests *if applied correctly*. Baseline log `evidence/baseline-panel-tests.log:16` records "60 passed" ΓÇö **HISTORICALLY CLAIMED**, consistent with the 42 test functions plus parametrization I counted by grep.
- Calibration boundary claims are honest and tested: `calibration_harness.py:55-66` states `os_enforced: False`; `tests/test_panel_calibration_harness.py:39-46` asserts the key is readable and forbids calling the fixture blind. `safe_public_path` (line 30) rejects absolute/`..`/escape paths; `public_artifacts` excludes private.
- Tripwire/verifier/test section names agree with contract `REPORT_SECTIONS` (compare `correlation_tripwire.py:14-20`, `panel_dispatch_contract.py:60-66`).

## ATTEMPTED BREAKS
- **The patch breaks all 60 tests as written.** It imports `tools.panel_citation_verifier` (patch line 8), a module that does not exist anywhere (`tools/` glob has no such file; the verifier lives in the mission dir). Applying it unchanged causes ImportError at collection. It also presupposes creating a file under `tools/` ΓÇö outside mission write-scope ΓåÆ `REQUIRES AUTHORIZATION`.
- **Tripwire suppression via fake refutation:** `correlation_tripwire.py:176-185` clears warnings (including near-identical ΓëÑ0.90) whenever any report's DISAGREEMENTS contains common keywords (`wrong`, `challenge`, `disagree` ΓÇö line 22-26). Two colluding near-identical reports plus trivial "disagree" boilerplate clears the wire. No test covers this.
- **Answer-key is a legal contract artifact:** `calibration/private/answer-key.json` sits under allowed root `missions/` (`panel_dispatch_contract.py:79-88`) and is not a `_SECRET_NAMES`/`_PROTECTED_PATH_PARTS` match, so a dispatcher can pass it into a panel prompt; `VERDICT_BEARING_ARTIFACTS` (line 75) doesn't block it. The proposed patch doesn't fix this. GOVERNANCE GAP.
- Citation path safety held: `..`, absolute, `C:/`, symlink-escape, empty file, reversed ranges all rejected (`citation_verifier.py:118-131`).

## ASSUMPTIONS CHALLENGED
- "60 tests preserved" assumes tests-run; I ran none (permission-gated). Green status rests on the committed log.
- Three duplicated regexes (`panel_dispatch_contract.py:100`, `correlation_tripwire.py:27`, `citation_verifier.py:17-24`) can drift silently; no test binds mission constants to contract constants.
- Line ~187-192 of the tripwire: vacuous `all([])` appends "same conclusion with different citations (not flagged)" even with no independent pairs ΓÇö misleading reason.
- `__pycache__/` inside the mission dir is untracked residue (provenance rule ┬º3.5).

## COULD NOT VERIFY
- Actual test execution (60, 7, 11, 5) ΓÇö shell denied; logs only.
- `answer-key.json` contents (per instruction).
- Whether applying the patch end-to-end passes anything.

## DISAGREEMENTS
- None with the harness's boundary honesty. I dispute treating the patch as reviewable-complete: without a companion patch creating/moving the verifier module into `tools/`, it is unappliable. **Owner decisions required:** (1) authorize `tools/panel_citation_verifier.py` creation + patch application, mandatory vs. opt-in `repo_root`; (2) answer-key exclusion in contract or external evaluator; (3) tripwire routing policy (advisory-only confirmed); (4) commit/no-commit.