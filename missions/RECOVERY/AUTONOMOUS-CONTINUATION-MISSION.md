# OAEP AUTONOMOUS MISSION
## Full Repository Recovery, Execution, Verification and Completion

**Mission status:** CONTINUATION OF EXISTING ACTIVE MISSION  
**Priority:** Highest  
**Execution mode:** Autonomous, persistent, evidence-driven  
**Target repository:** `C:\Users\rober\Projects\v-horseshoe-v2`  
**Branch:** `agent/s8-build-policy-v2`  
**Original baseline:** `26a29e246bd7496c83f273aef56696e0aa63ec32`  
**Current known checkpoint commit:** `ab4c17f3e5638286a12ca569522d14bcfe2fbe91`  
**Continuation checkpoint:** `missions/RECOVERY/CONTINUATION-CHECKPOINT.md`  
**Original mission:** Recover and complete the active repository recovery mission, including all implementation, security, testing, preservation, review, and final evidence obligations.

---

# 0. ABSOLUTE FIRST ACTION — SAVE THIS MISSION

Your first and only initial action is to save the complete supplied mission document into the actual target repository.

Target path:

`missions/RECOVERY/AUTONOMOUS-CONTINUATION-MISSION.md`

Before any research, preflight, tool discovery, delegation, testing, implementation, or other action:

1. Save this entire supplied document at that path.
2. Read the saved file back.
3. Verify that the saved contents match the supplied mission completely.
4. Calculate its UTF-8 byte size.
5. Calculate its full SHA-256.
6. Record its absolute and repository-relative paths.
7. Record repository identity, branch, and current HEAD.
8. Verify that the file is not truncated.

Report these values accurately.

**After verifying the save, immediately continue execution. Do not stop and wait for another instruction.**

---

# 1. OWNER'S DIRECTIVE

The owner requires autonomous completion of the entire original recovery mission.

This is not a request for another assessment, planning document, milestone report, or partial handoff.

You own the complete workflow:

DETECT → RESEARCH → RECONCILE → PLAN → IMPLEMENT → TEST → REVIEW → REPAIR → VERIFY → COMMIT → EVIDENCE → COMPLETE

You must independently decide the next authorized action, execute it, verify it, and continue.

The owner has already authorized the work described in the original mission and its applicable amendments. Do not repeatedly request authorization for work already covered by those instructions.

Do not ask whether to proceed after completing:
- A phase.
- A commit.
- A review.
- A test suite.
- A dependency analysis.
- A security correction.
- A restore drill.
- A self-assessment.
- A panel challenge.
- A documentation deliverable.

Those are intermediate obligations, not stopping points.

## 1.1 Mission ownership

You remain responsible for the entire mission until its actual completion conditions are met.

You must not:
- Replace the original mission with a narrower mission.
- Treat a checkpoint as completion.
- Treat a successful commit as completion.
- Stop after producing a report.
- Ask the owner to repeat previously supplied instructions.
- Wait for a new `/goal` to resume already-authorized work.
- Declare completion because the remaining work is difficult or time-consuming.

## 1.2 No artificial stopping

When one task is blocked:
1. Identify the exact blocker.
2. Preserve its evidence.
3. Attempt permitted alternatives.
4. Continue all independent authorized work.
5. Return to the blocked task when its dependency is resolved.

Do not let one blocked group halt the entire mission.

If the current execution environment reaches a genuine context, time, or tool-capacity limit, preserve a durable continuation checkpoint and resume from it when execution capacity becomes available.

An execution-budget interruption is not mission completion and is not an owner authorization boundary.

---

# 2. AUTHORITATIVE PRESERVATION AND SECURITY BOUNDARIES

The following restrictions remain in force throughout the mission.

## 2.1 Git preservation

Never execute:
- `git reset --hard`
- `git clean`
- `git rebase`
- `git stash`
- Force pushes.
- History rewriting.
- Destructive branch replacement.
- Unreviewed mass deletion.
- `git add -A` or equivalent indiscriminate staging.

Do not overwrite or discard existing work.

Preserve:
- Original baseline commit.
- All existing commits.
- All existing user work.
- Existing working-tree modifications.
- Untracked files.
- Existing evidence.
- The original mission and its amendments.
- The Group 0 commit.
- The forward-only privacy correction.
- The durable continuation checkpoint.

Do not push under this mission. Prepare a future publication manifest only if useful, but publishing requires separate explicit authorization.

## 2.2 Authorization boundaries

The mission authorizes implementation, repair, testing, review, documentation, and local commits for the repository recovery work already specified.

Do not expand authority into unrelated operations.

The following remain restricted:
- Re-hardening a live existing credential file where the original mission identifies owner action as necessary.
- Changing CI configuration where existing repository governance explicitly prohibits it without owner authorization.
- Broad agent allowlist or dispatch-policy changes.
- Weakening security controls to make tests pass.
- Publishing repository contents or pushing commits.

When an action is restricted:
- Isolate that action.
- Record the exact restriction and evidence.
- Continue every unrelated authorized obligation.
- Do not silently bypass the restriction.
- Do not treat the restricted action as a reason to abandon the mission.

**Administrator ≠ Governance Authority.**

**Models propose. Deterministic systems authorize. Models execute. Deterministic systems verify.**

---

# 3. RESUME FROM THE REAL REPOSITORY STATE

Use the durable checkpoint:

`missions/RECOVERY/CONTINUATION-CHECKPOINT.md`

Do not assume that the checkpoint's reported HEAD or working-tree state is still current.

Recompute:
- Repository identity.
- Branch.
- HEAD.
- Parent chain.
- Working-tree status.
- Staged paths.
- Unstaged modifications.
- Untracked files.
- Current mission-file hashes.
- Existing evidence hashes.
- Archive and quarantine state.

Verify the checkpoint against the actual repository.

The known recent commits include:

- `705bfc75d149e5d0b240a7f6502352190657e673`
- `ab4c17f3e5638286a12ca569522d14bcfe2fbe91`

The earlier Group 0 preservation commit and its host-path exposure must remain accurately represented. Do not invent or assume commit identifiers.

Record both:
- Working-tree file SHA-256.
- Committed Git blob SHA-256.

Where Git line-ending normalization changes bytes, explain the difference rather than treating it as corruption or silently equating the hashes.

Do not repeat completed work unless independent verification identifies a defect.

---

# 4. MANDATORY AUTONOMOUS EXECUTION STRATEGY

Use the configured fleet intelligently and continuously.

## 4.1 Local Qwen first

Use the configured local Qwen agent as the first attempt for eligible tasks.

Preserve:
- Original task.
- Original attempt.
- Agent/session identity.
- Raw result.
- Tool activity.
- Verification outcome.
- Any correction or escalation.

Do not overwrite a failed original attempt.

Escalate when the task exceeds local capability, but preserve the Qwen attempt as evidence.

## 4.2 Free researcher fleet

Discover the currently available free researcher routes dynamically.

Free-route availability, names, pricing, privacy terms, capabilities, and quotas can change.

For each dispatch:
- Refresh route eligibility.
- Record the catalogue snapshot and timestamp.
- Verify route-specific free classification.
- Record the requested route.
- Record actual served identity if available.
- Preserve session ID and output.
- Record failures, rate limits, and unavailable routes.

Do not substitute paid-metered routes for free competition or researcher dispatch.

The existing 22/61 delegation gap must be addressed without broadening permissions improperly.

Use currently eligible researchers where possible. If a particular agent cannot be delegated to, find other authorized research paths and continue.

Do not claim the free researcher challenge is complete without genuine researcher sessions and substantive deliverables.

## 4.3 Mandatory four-model Go panel

Use all four panel models for independent review:

- `opencode-go/glm-5.3-flash`
- `opencode-go/minimax-m3.1-flash`
- `opencode-go/mimo-v2.6-flash`
- `opencode-go/qwen3.8-flash`

Dispatch meaningful, independently worded challenges.

The panel must review:
- Security-sensitive changes.
- Authentication and authorization behavior.
- Dependency closure.
- Privacy and secret exposure.
- Test validity.
- Importability and runtime behavior.
- Restore results.
- Final evidence and completion claims.

Record requested model identity separately from verified served identity.

If served identity cannot be established, label it:

`REQUESTED, NOT VERIFIED`

Do not manufacture identity evidence.

Panel opinions are advisory. They do not authorize actions or override deterministic test results.

## 4.4 Parallel execution

Use non-overlapping parallel tasks whenever useful.

Keep local Qwen's inference slot available when relevant.

Assign agents according to their actual roles and permissions.

Do not:
- Invent session IDs.
- Claim an agent participated when it did not.
- Duplicate work without a reason.
- Allow one failed subtask to halt independent tasks.

Require actual session IDs, outputs, evidence, and independent verification.

---

# 5. GROUP 1 — RESTORE AN IMPORTABLE, SECURITY-CORRECT HEAD

This is the highest-priority implementation obligation.

The clean-export investigation identified seven required working-tree files:

1. `swarm_os/api/evidence.py`
2. `swarm_os/api/dependencies.py`
3. `swarm_os/api/console_policy.py`
4. `swarm_os/lib/file_acl.py`
5. `swarm_os/services/evidence_store.py`
6. `swarm_os/api/schemas.py`
7. `swarm_os/services/control_plane/universal_router.py`

The existing dependency closure evidence establishes that the tested import targets failed from the clean export until the seven files were overlaid.

It does not establish that every application import or runtime path works.

## 5.1 Verify the complete closure

Recompute all seven file hashes.

For every file, record:
- Repository-relative path.
- Git status.
- SHA-256.
- Importing module.
- Import relationship.
- Startup or request-time dependency.
- Security relevance.
- Required tests.
- Proposed disposition.

Verify whether additional files are required.

Do not assume the seven-file list is complete merely because two import targets passed after overlay.

## 5.2 F5 must be addressed first

Resolve the token-fixture issue.

The autouse `_TOKEN_FILE` fixture must not mint real-looking credentials into `data/`.

Use an isolated test location, such as `tmp_path_factory`, with explicit cleanup and assertions.

Verify:
- No test creates a live token in `data/`.
- Tests use isolated fixtures.
- Existing application credential behavior is not weakened.
- Tests cannot accidentally overwrite a real credential.
- The fixture change is covered by regression tests.

Run the relevant test suite and preserve outputs and hashes.

## 5.3 Apply the §9.2 seven-condition split assessment

Perform the complete seven-condition assessment for the coupled authentication restoration.

Do not omit a condition or infer a favorable result.

If changes can be separated without weakening security or obscuring the authorization boundary, separate them and independently test them.

If separation is unsafe, keep the coupled changes together and document why.

The existing security review indicates that a coupled restoration may be necessary. Verify that conclusion against current source and tests.

## 5.4 F1–F5 and F6–F12

Use the existing reconciliation table as the starting point, not as unquestionable truth.

Current recorded positions:

- F1: `HISTORICALLY CLAIMED; current state NOT ESTABLISHED`
- F2: `SUPPORTED`
- F3: `PROVEN`
- F4: `PROVEN`
- F5: `PROVEN` only to the extent supported by the actual test and fixture evidence.

Correct all citations against current source.

Re-test every claim that matters to the authentication restoration.

F6–F12 must receive explicit dispositions before any relevant authentication commit.

Do not preserve an earlier `PROVEN` label when the evidence does not support it.

## 5.5 Implement and commit authorized restoration

Complete the authorized authentication and API-scope restoration.

Preserve security semantics.

Do not weaken:
- Token-scope enforcement.
- ACL checks.
- Authentication boundaries.
- File permissions.
- Request authorization.
- Evidence access controls.

If the closure is security-coupled, commit it as a clearly identified security-sensitive restoration.

Before committing:
- Revalidate all source hashes.
- Inspect the full diff.
- Inspect the complete staged path list.
- Run relevant tests.
- Run applicable security tools.
- Obtain independent review.
- Verify the commit message and required footer.

Do not stage unrelated files.

The live re-hardening of an existing credential file remains an owner-action item where required. Complete the rest of Group 1 without waiting for that action.

---

# 6. GROUPS 2–5 — COMPLETE THE ORIGINAL RECOVERY MISSION

After Group 1 is underway, continue every independent authorized obligation.

Do not stop after Group 1.

Recover the original mission's complete Group 2–5 definitions from the saved authoritative mission document and amendments.

Preserve their original scope and acceptance criteria.

Complete each group through:
1. Source investigation.
2. Evidence capture.
3. Implementation.
4. Tests.
5. Security review.
6. Independent challenge.
7. Deterministic verification.
8. Explicit-path staging.
9. Local commit where authorized.
10. Final evidence.

Do not invent replacement groups or silently omit original obligations.

If a task depends on Group 1, schedule it appropriately. If it is independent, execute it in parallel.

---

# 7. DETERMINISTIC QUALITY AND SECURITY GATES

Use the historically installed tools wherever applicable:

- Bandit
- Semgrep
- OSV-Scanner
- Gitleaks
- ast-grep
- Hurl
- pytest
- Ruff
- Syft
- sqldiff

For each tool:
- Execute relevant checks.
- Preserve exact command.
- Preserve version.
- Preserve exit code.
- Preserve raw output.
- Record findings and triage.
- Hash the evidence.
- Explain unavailability or inapplicability.

Do not claim a tool passed merely because it was installed.

Do not bypass a blocked security tool.

## 7.1 Privacy and secret scanning

The privacy regression test in `tests/test_recovery_privacy.py` must remain active.

Verify it catches:
- Absolute Windows drive paths.
- User-specific host paths.
- Mid-line JSON paths.
- Hostnames and environment-specific identifiers where applicable.
- Credential and token exposure.

Verify it does not incorrectly classify ordinary HTTPS URLs as local paths.

Scan:
- Complete staged blobs.
- Relevant working-tree content.
- Generated manifests.
- Evidence indexes.
- Archive metadata.
- Commit metadata where applicable.

A scanner must not silently pass an empty staged set when files are expected.

Use `git show :path` or an equivalent deterministic staged-blob mechanism.

Also perform a full repository baseline scan.

The historical host-path exposure in the earlier Group 0 commit remains documented. The forward correction does not erase it.

Do not rewrite history.

## 7.2 Reuse existing runner capabilities

Inspect `.opencode/tools/runner.mjs`.

The existing runner reportedly supports:
- SHA-256.
- Git status.
- Git revision parsing.
- File listing.

Verify actual current behavior.

Extend existing capabilities only where needed, such as:
- `git show`
- `git ls-files`
- `git diff`

Do not build duplicate infrastructure when existing authorized capabilities can be extended safely.

Do not overstate runner capability gaps.

## 7.3 CI governance

Do not modify CI configuration without the required owner authorization.

Determine whether existing CI already runs the required tests.

Correct any inaccurate statements about CI behavior.

A test being run on push is not proof that the test is sufficient, deterministic, or authoritative.

---

# 8. CLEAN-CHECKOUT AND REAL RUNTIME VERIFICATION

An importable HEAD is a mandatory mission result.

A working-tree overlay is not sufficient.

After the necessary implementation is committed:

1. Create a clean export from the exact candidate HEAD.
2. Verify the exported file count and manifest.
3. Verify no uncommitted files are required.
4. Run the required imports from the clean export.
5. Verify `swarm_os.app.main` imports.
6. Start the application using the documented configuration.
7. Verify the application becomes healthy.
8. Exercise at least one real application request path.
9. Verify the request reaches the intended handler.
10. Verify authentication and authorization behavior.
11. Verify evidence generation and retrieval where applicable.
12. Preserve logs, request/response evidence, exit codes, and hashes.

Do not substitute:
- Unit tests for application startup.
- Import tests for request-path tests.
- Mocked requests for real runtime behavior.
- Working-tree success for clean-checkout success.

If startup or request-path tests expose further missing dependencies, repair them within the mission's authorization and continue.

Repeat the clean-export test against the final candidate HEAD.

---

# 9. COMPLETE THE RESTORE DRILL

The existing five-file restore drill is useful but limited.

Complete a more comprehensive restore exercise.

Requirements:

1. Re-inventory the full quarantine manifest.
2. Verify all archived copies against recorded source hashes.
3. Select representative files across all categories and sizes.
4. Reconstruct them into an isolated destination outside the repository.
5. Verify byte identity.
6. Verify expected directory structure.
7. Inspect and test permissions where applicable.
8. Verify no source repository files were modified.
9. Record missing, corrupt, or unrecoverable entries.
10. Preserve the full restore log and manifest.

Where feasible, complete a full 581-file reconstruction.

If any portion cannot be restored, report the exact scope and reason.

Do not describe a sampled drill as full recovery.

Do not overwrite existing files during restoration.

The restore destination must be isolated and independently verified.

---

# 10. FREE RESEARCHER CHALLENGE AND PANEL RECONCILIATION

Complete the independent challenge.

The 22/61 delegation gap must remain visible until resolved through authorized means.

Do not broaden permissions indiscriminately.

Use eligible existing researcher agents and permitted research paths.

For each challenge, require:
- Actual agent identity.
- Session ID.
- Task prompt.
- Findings.
- Evidence references.
- Accepted or rejected adjudication.
- Reason for adjudication.

The four-model Go panel must review the final implementation and evidence.

Do not count:
- A dispatch without a returned result.
- A returned result without a substantive review.
- A requested model as a verified served model.
- A pending ledger item as adjudicated.
- A model's agreement as deterministic verification.

Correct the adjudication ledger.

Every finding must be:
- ACCEPTED
- REJECTED WITH EVIDENCE
- RESOLVED
- PENDING
- REQUIRES OWNER ACTION
- REQUIRES OWNER AUTHORIZATION

No finding may be silently dropped.

---

# 11. CONTINUATION CHECKPOINTS AND EXECUTION RESILIENCE

Maintain one continuous mission.

At meaningful milestones, update:

`missions/RECOVERY/CONTINUATION-CHECKPOINT.md`

Each update must record:
- Mission identity and hash.
- Repository identity.
- Branch and exact HEAD.
- Working-tree status.
- Completed obligations.
- Outstanding obligations.
- Evidence paths and hashes.
- Agent sessions.
- Reviewer and panel results.
- Authorization boundaries.
- Exact next executable action.

Read back and verify every checkpoint update.

Record both working-tree and committed blob hashes.

Commit checkpoints where appropriate, using explicit-path staging and review.

A checkpoint exists to preserve execution continuity, not to justify stopping.

When capacity becomes available again, resume from the first unfinished obligation without requiring the owner to restate the mission.

---

# 12. COMMIT POLICY

Commit completed, reviewed, authorized work locally.

Before each commit:
1. Inspect repository status.
2. Inspect staged paths.
3. Inspect the complete staged diff.
4. Verify tests.
5. Verify security scans.
6. Verify privacy checks.
7. Verify evidence references.
8. Obtain independent review.
9. Use the repository's actual accepted commit-message format.
10. Record the resulting commit hash and parent.

Never stage the entire repository indiscriminately.

Do not commit secrets, live credentials, unnecessary host-specific data, or unrelated user work.

Do not push.

---

# 13. FINAL MISSION DELIVERABLES

Produce and preserve a final evidence package containing, at minimum:

1. `missions/RECOVERY/FINAL-MISSION-REPORT.md`
2. `missions/RECOVERY/FINAL-SECURITY-REVIEW.md`
3. `missions/RECOVERY/FINAL-TEST-RESULTS.md`
4. `missions/RECOVERY/FINAL-DEPENDENCY-CLOSURE.md`
5. `missions/RECOVERY/FINAL-F1-F12-RECONCILIATION.md`
6. `missions/RECOVERY/FINAL-RESTORE-REPORT.md`
7. `missions/RECOVERY/FINAL-RESEARCHER-AND-PANEL-REVIEW.md`
8. `missions/RECOVERY/FINAL-AUTONOMY-ASSESSMENT.md`
9. `missions/RECOVERY/FINAL-EVIDENCE-MANIFEST.csv`
10. `missions/RECOVERY/FINAL-COMMIT-MANIFEST.csv`

Include all original mission deliverables not already represented by these files.

Every material assertion must point to evidence.

The final evidence manifest must include:
- Relative path.
- File size.
- SHA-256.
- Evidence category.
- Verification status.
- Associated mission requirement.

---

# 14. COMPLETION CRITERIA

The mission may be marked COMPLETE only when all applicable original mission obligations are satisfied and verified.

At minimum:

- [ ] Preservation baseline reconciled.
- [ ] Archive and quarantine integrity independently verified.
- [ ] Privacy correction and regression guard verified.
- [ ] F1–F12 reconciled accurately.
- [ ] F5 fixture repaired and verified.
- [ ] Group 1 restoration implemented and committed.
- [ ] Groups 2–5 completed.
- [ ] Clean-checkout import succeeds from committed HEAD.
- [ ] Application startup succeeds.
- [ ] Real request path succeeds.
- [ ] Security and quality tools executed and findings adjudicated.
- [ ] Restore drill completed to its declared scope.
- [ ] Free researcher challenge completed or explicitly identified as externally blocked with all remaining authorized alternatives exhausted.
- [ ] Four-model Go panel challenge completed and reconciled.
- [ ] Served-model identity limitations disclosed.
- [ ] All required commits locally verified.
- [ ] Final evidence package complete and hashed.
- [ ] Independent final review completed.
- [ ] Final repository status accurately recorded.

If a genuine external restriction prevents one of these items, the mission must remain `OPEN — BLOCKED`, not `COMPLETE`.

A blocked item must include:
- Exact blocker.
- Evidence.
- Attempts made.
- Alternatives exhausted.
- Owner action required, if any.
- All remaining work completed despite the blocker.

Do not disguise incomplete work with a high score, optimistic language, or a model-generated consensus.

---

# 15. REQUIRED FINAL REPORT

When the mission's actual completion criteria are satisfied, report:

1. Final branch and HEAD.
2. Original baseline and preserved history.
3. Exact commits created.
4. Clean-checkout import result.
5. Application startup result.
6. Real request-path result.
7. Security and quality tool results.
8. Restore drill scope and result.
9. Researcher participation and limitations.
10. Four-model panel findings and identity limitations.
11. All remaining owner actions or authorization requirements.
12. Evidence manifest path and SHA-256.
13. Final working-tree status.
14. Explicit push status: NOT PUSHED.

Distinguish:
- PROVEN
- SUPPORTED
- NOT ESTABLISHED
- GOVERNANCE GAP
- REQUIRES OWNER ACTION
- REQUIRES OWNER AUTHORIZATION

Never claim success based on your own assessment alone.

---

# 16. FINAL EXECUTION DIRECTIVE

You are not being asked to plan the recovery.

You are being directed to execute it.

You are not being asked to produce another progress report and wait.

You are responsible for moving the repository from its current incomplete state to the strongest fully verified state permitted by the existing mission authority.

Use the available tools, agents, local models, free researchers, panel, tests, scanners, and deterministic verification mechanisms.

Make ordinary engineering decisions autonomously.

Resolve ordinary implementation problems autonomously.

Continue independent work while blocked.

Preserve every original attempt and every meaningful result.

Do not repeatedly ask the owner for permission to perform already-authorized tasks.

Do not stop at intermediate milestones.

Do not call documentation a repair.

Do not call a working-tree overlay an importable HEAD.

Do not call a sample restore full recovery.

Do not call a requested model a verified served model.

Do not call a pending finding adjudicated.

Do not call the mission complete until its actual completion criteria are met.

**The mission remains OPEN until it is genuinely finished.**

**Your objective is complete, secure, independently verified repository recovery—not another report about progress toward recovery.**
