## INDEPENDENTLY VERIFIED

- **Scope honesty is real.** `citation_verifier.py:1-6,165` limits the module to resolution; `tests/test_panel_evidence_citation_verifier.py:95-99` asserts no `semantic_support` attribute. `correlation_tripwire.py:1-6,99-193` never rejects ΓÇö only sets `warning`.
- **Path escape is closed** (`citation_verifier.py:119-128`, `_inside :98-103`): absolute, `..`, and resolved-path escapes all fail closed.
- **Counts reconcile** with the files: 12 / 7 / 5 passed (`evidence/*-tests.log`), 60 contract tests green, `BASELINE_EXIT=0`.
- **Access boundary is honestly labeled**: `calibration_harness.py:55-66` returns `os_enforced: False`, `same_user_can_read: True`; `tests/test_panel_calibration_harness.py:39-47` asserts the key **is** readable; `PROPOSED-PANEL-INTEGRATION.md:41-45` says "not blind". No doc claims blind/hidden. `tools/panel_dispatch_contract.py` imports neither new module (grep: 0 matches).

## ATTEMPTED BREAKS

- **A1 Anchor truncation ΓåÆ false resolve.** `citation_verifier.py:22` excludes whitespace from the anchor; `CANDIDATE_RE:24` swallows the same span. `a.py:1#line one` anchors on `line`; "one" is dropped, not flagged. `tests/ΓÇª:72-74` codifies it. A vanished multi-word anchor still resolves ΓåÆ mission negative case 7 false-negative.
- **A2 Hash check fails OPEN.** `:145-149` ΓÇö if `expected_hashes` lacks the exact key (case, `./`, or no manifest at all), `expected` is None ΓåÆ no issue ΓåÆ stale/wrong-version citations pass silently. Mission items 4-5 hold only conditionally on caller-supplied data.
- **A3 "Citation to a different version" is undetectable** without an anchor: `:150-154` checks the anchor against the *current* file.
- **A4 Independence proxy is citation-set inequality.** `correlation_tripwire.py:137-146` + `_CITATION_RE:27` include the line number, so `a.py:100` vs `a.py:200` = "different citations" ΓåÆ two near-identical reports are filed as `independent_pairs`, **not warned**.
- **A5 One note disables the tripwire.** `:175-185` sets `warning = False` if any DISAGREEMENTS section matches `_REFUTE_RE:22-26` ("wrong", "unsupported", "challenge", "contradict"). "- Nothing wrong found." clears near-identical and shared-claim warnings. No test covers suppression of a raised warning.
- **A6 Collusion of two is invisible** (`:168` requires ΓëÑ3); `_claims:92` parses only `-`/`*` bullets; `:163` excludes any claim carrying `file:line` ΓåÆ citation padding evades it.
- **A7 Dead band.** `:137-158`: ratio 0.50ΓÇô0.89 with equal verdict yields no warning and no record.
- **A8 Verdict unscoped.** `:66-70` takes the first PASS/FAIL token anywhere; the contract mandates the token but not its position (`tools/panel_dispatch_contract.py:280-282`). "must not FAIL" in prose flips the verdict ΓåÆ the all-PASS signal (`:110-128`) never fires.
- **A9 Proposed patch rejects on non-citations.** `patches/ΓÇªpatch:26-32` + regex `:17-25` matches "ratio 0.9:1"/URLs ΓåÆ whole report rejected; it passes no hashes, so `PROPOSED-PANEL-INTEGRATION.md:20` cannot pass; it duplicates the module (`:15-17`).
- **A10 Nothing is preserved or linked.** `TripwireResult:36-48` carries no report hash/route/session id.
- **A11** `public_artifacts()` (`:20-52`) would absorb `public/__pycache__/*.pyc` into `manifest_sha256()`; the key is unhashed ΓåÆ key/fixture drift undetectable.

## ASSUMPTIONS CHALLENGED

- "Different citations ΓçÆ independent justification" is encoded in code and in the field name `independent_pairs` (`:42,143,158`) ΓÇö the mission forbids independence claims from textual difference (`MISSION.md:142`). Rename to `different_citation_pairs`.
- Mission Objective 2 case 1 is met only for textually identical reports with equal citation sets (A4-A7); cases 2/3/6 are partially covered.
- `calibration/public/README.md:7` ("the owner/evaluator controls scoring separately") reads as a separation the filesystem does not provide (A-above: key is same-user readable, PROVEN).

| Option | Cost | Cannot guarantee |
|---|---|---|
| A. Fail-closed anchors + mandatory hash manifest | medium | semantic support; true independence |
| B. Fix evasions only: A1, A2, A5, A6, A7, A11 + rename field | low | padded-collusion detection |
| C. Document limits only | lowest | any false-negative remains |

**Recommendation: B**, plus A's hash manifest as a separate authorization item; C's wording fixes now. Verify by adding negative tests per A1/A2/A5/A6/A7 (trips must fail) and a positive test that a refutation does **not** clear a raised warning.

## COULD NOT VERIFY

- No test executed (read-only); all findings are code-reading `INFERRED`, not reproduced.
- `calibration/private/answer-key.json` not read ΓÇö content, fixture match, holdout presence unknown.
- No real panel reports exist in-repo (prompts only) ΓåÆ tripwire false-positive rate on genuine output: **NOT ESTABLISHED**.
- Symlink/junction escape and Windows drive-relative paths reasoned, not executed.
- Whether any prior calibration ran under a separate account: **NOT ESTABLISHED** ΓÇö treat prior scores as contaminated absent proof.

## DISAGREEMENTS

- Disagree that the mission's correlation cases are satisfied as implemented (A4-A7).
- Agree with keeping the tripwire out of the contract validator (`PROPOSED:30-32`), but a warning never persisted or routed has no effect; minimum: record warning + report hashes + round IDs.
- Disagree with retaining `independent_pairs` and with the patch's own required test list (`PROPOSED:19-22`), which its code cannot satisfy (A9).