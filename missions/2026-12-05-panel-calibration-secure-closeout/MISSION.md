# MISSION: Panel Calibration Security, Integration Review, and Safe Close-Out

## FIRST ACTION — SAVE AND STOP

Save this complete mission to:

`missions/2026-12-05-panel-calibration-secure-closeout/MISSION.md`

Read it back and report:

- Repository-relative path.
- Absolute path.
- UTF-8 byte size.
- Line count.
- Full SHA-256.
- Confirmation that the saved file matches this mission.

Then STOP and wait for `/goal`.

Do not begin research, dispatch, implementation, Git staging, committing, or pushing before receiving `/goal`.

---

## 1. OBJECTIVE

Continue the existing panel-upgrade work and close it out safely.

The mission has five objectives:

1. Design and implement a genuinely independent evaluator boundary for calibration answer keys.
2. Add a semantic-support heuristic to help reviewers identify weak citations.
3. Prepare a defensible repeated-trial calibration protocol.
4. Review and integrate the previous panel-upgrade work where authorized.
5. After all acceptance requirements are satisfied, commit and push the complete relevant panel-upgrade work safely.

The panel remains advisory.

Deterministic verification and explicit owner authorization remain authoritative.

The OAEP Hyper-V pilot remains independent and must not become a prerequisite or be included in this panel commit unless separately authorized.

## 2. AUTHORIZATION

The user explicitly authorizes this mission to:

- Research existing panel work.
- Create and modify implementation and test files.
- Create and modify mission evidence and reports.
- Prepare and review proposed integration patches.
- Implement approved changes to the panel integration, subject to the restrictions below.
- Run relevant local tests.
- Stage reviewed panel-upgrade files.
- Create commits for the completed panel-upgrade work.
- Push those commits to the verified current branch and its configured upstream.

This is explicit authorization for commit and push, but it is not permission to include unrelated repository changes or bypass verification.

### Protected boundaries

The following remain prohibited:

- No `.opencode/**` writes.
- No `AGENTS.md` writes.
- No `skills/**` writes.
- No credential or token file access.
- No printing, copying, hashing, moving, or modifying credential values.
- No token rotation or environment changes.
- No host or Hyper-V operations.
- No destructive Git operations.
- No `git reset`, `git rebase`, `git stash`, `git clean`, force push, or history rewriting.
- No modification of OAEP pilot artifacts.
- No silent replacement of existing panel evidence or original model attempts.

Do not use blanket staging commands such as `git add .` or `git add -A`.

Do not stage unrelated user changes.

If a necessary change violates these boundaries, stop and report the authorization required.

## 3. INITIAL RESEARCH AND REPOSITORY INVENTORY

Before implementation:

1. Inspect Git status, current branch, HEAD, configured upstream, and remotes.
2. Preserve the initial repository state in the evidence report.
3. Identify existing tracked modifications and untracked files.
4. Identify all panel-upgrade work from previous mission folders.
5. Locate the two proposed patches:

   - `panel-citation-verifier-new-module.patch`
   - `panel-contract-citation-integration.patch`

6. Read both complete patches.
7. Check their application compatibility without applying them.
8. Determine their dependencies and whether either conflicts with current source.
9. Inspect the citation verifier, correlation trip-wire, calibration harness, and their tests.
10. Review the existing 60 panel contract tests and the reported 94-test result.

Do not infer that an artifact exists solely because a previous report names it.

Record exact paths, file sizes, hashes, and relevant line references.

Identify which panel artifacts are tracked, untracked, modified, duplicated, or superseded.

Preserve the original reports and session exports.

## 4. OBJECTIVE A — INDEPENDENT EVALUATOR BOUNDARY

### Problem

The existing calibration answer key is readable by the same Windows user running the agent.

The current harness therefore does not establish blind or hidden calibration.

A repository rule, hidden filename, prompt instruction, or script convention cannot protect the key from an agent running with the same user's filesystem permissions.

### Required design

Design an evaluator boundary using a separate low-privilege Windows identity or an equivalent independently enforced security boundary.

The design must include:

- A separate evaluator identity.
- An answer-key directory readable only by that evaluator identity.
- Explicit restrictive filesystem ACLs.
- A controlled submission interface for model findings.
- An evaluator process that reads the key internally and returns scores without returning the key.
- An auditable record of submitted findings, scoring, and evaluator identity.
- A documented process for owner administration and recovery.
- A clear separation between reviewer access and evaluator access.

The evaluator must not expose answer keys through:

- Standard output.
- Error messages.
- Logs.
- Temporary files accessible to reviewers.
- Debug output.
- Exception traces.
- Shared work directories.
- Tool responses.
- Repository artifacts.

### Owner-run script

Prepare an owner-operated setup script.

Requirements:

- Dry-run is the default.
- Actual account creation and ACL changes require explicit owner invocation.
- No automatic execution during agent startup.
- No automatic privilege escalation.
- No credential or token handling.
- No secret values in command arguments or logs.
- Explicit reporting of intended account and ACL changes.
- Safe handling of existing accounts and directories.
- Refuse unexpected or ambiguous configurations.
- Provide a rollback plan that does not delete user data.

A process name, environment variable, or self-declared owner flag is not a trustworthy security boundary.

Do not claim the script can reliably detect every agent shell.

The actual security boundary must be enforced by Windows identity and filesystem permissions.

### Required tests

Prepare tests for:

1. Reviewer identity cannot read the answer key.
2. Reviewer identity cannot list the protected answer-key directory.
3. Reviewer identity cannot overwrite or replace the key.
4. Evaluator identity can read the key.
5. Evaluator can score a submitted finding.
6. Evaluator output does not disclose the key.
7. Logs and errors do not disclose the key.
8. Unauthorized submissions are rejected.
9. Setup script dry-run does not make changes.
10. Existing user data is preserved.

Tests that require actual Windows identity or ACL enforcement must be clearly separated from ordinary unit tests.

Do not claim the security boundary is established merely because mocked permission tests pass.

### Execution restriction

This mission authorizes preparation and testing of code that can run in an isolated test environment.

Do not create Windows accounts, change host ACLs, or execute owner-only setup operations during this mission.

Those actions require the owner to run the approved script separately.

If the boundary cannot be established without owner execution, report:

**NOT ESTABLISHED — REQUIRES OWNER ACTION.**

Do not run models on hidden calibration fixtures until the boundary is independently verified.

## 5. OBJECTIVE B — SEMANTIC-SUPPORT HEURISTIC

Add a leads-only semantic-support aid.

Its purpose is to flag citations that resolve successfully but appear unrelated to the claim.

Examples:

- Claim says authentication is enforced, citation discusses logging.
- Claim says a permission is denied, citation only shows a permission check being declared.
- Claim says a test passed, citation contains no test result.
- Claim describes a function's behavior, citation points to an unrelated function.

The heuristic may examine:

- Claim terms.
- Citation text.
- Identifiers and function names.
- Relevant surrounding lines.
- Evidence anchors.
- Contradictory or missing terminology.

It must produce:

- Original claim.
- Citation.
- Resolved evidence.
- Matched terms or identifiers.
- Missing or contradictory indicators.
- A warning or confidence indication.
- An explicit explanation of the heuristic's limitations.

### Mandatory limitation

Term overlap does not prove semantic support.

A citation can contain every important keyword and still fail to support the claim.

The result must be labeled:

**LEAD ONLY — HUMAN/INDEPENDENT REVIEW REQUIRED.**

It must never silently approve, reject, or rewrite a panel verdict.

Add positive and negative tests, including keyword-overlap examples that are semantically misleading.

## 6. OBJECTIVE C — REPEATED-TRIAL CALIBRATION PROTOCOL

Prepare a complete protocol before running calibration.

The initial proposed design is:

- 10 controlled fixture seeds.
- 6 interacting or multi-file defect scenarios.
- 2 clean controls.
- 2 NOT_ESTABLISHED scenarios.
- 3 repeated runs per model and fixture.
- Four configured panel models.
- 120 planned model evaluations, assuming all routes remain available.

Treat these numbers as a proposed protocol, not completed experiments.

Record any reason to revise them.

### Trial controls

The protocol must specify:

- Fixed prompts and evaluation instructions.
- Fixture version and hash.
- Model route and actual served identity.
- Session ID.
- Trial number.
- Randomized or counterbalanced execution order.
- Access-control verification.
- Answer-key version.
- Reviewer output preservation.
- Scoring rules.
- Treatment of unavailable routes and failed dispatches.

Do not silently substitute models.

Do not replace failed attempts.

### Required metrics

Measure:

- Unique valid findings.
- Shared valid findings.
- Shared misses.
- False positives.
- Unsupported claims.
- Citation-resolution quality.
- Semantic-support review outcomes.
- Correct NOT_ESTABLISHED responses.
- Reproducibility across repeated runs.
- Clean-control specificity.

### Statistical reporting

Use appropriate confidence intervals for reported proportions.

Account for repeated observations on the same fixture. Do not treat every repeated run as an independent seed.

Where appropriate, report both:

- Run-level results.
- Fixture-level results.

Explain sample-size limitations.

Do not claim statistical significance, model superiority, or reliable model specialties without adequate evidence.

Do not run models on hidden fixtures until the evaluator boundary has passed its independent access-control tests.

## 7. OBJECTIVE D — REVIEW AND INTEGRATE PREVIOUS PANEL WORK

Review the existing panel-upgrade implementation.

Relevant work includes:

- `tools/panel_dispatch_contract.py`
- Existing 60 contract tests.
- Citation verifier.
- Correlation trip-wire.
- Calibration harness.
- Existing five-seed floor results.
- Panel reports and session exports.
- Previous mission evidence.
- Proposed citation integration patches.
- Previous protected-file proposals.

### Patch review

Review both patches in full:

1. `panel-citation-verifier-new-module.patch`
2. `panel-contract-citation-integration.patch`

Verify:

- Exact target files.
- Complete added and removed lines.
- Dependencies between patches.
- Whether the module patch must precede the integration patch.
- Whether the proposed hook is called on the real runtime path.
- Whether failures are handled safely.
- Whether existing behavior is preserved.
- Whether tests cover actual integration behavior.
- Whether the patch introduces security or compatibility risks.

Do not apply a patch merely because `git apply --check` succeeds.

If integration is safe and within authorization, implement the necessary changes and tests.

The new module must be included with any integration that depends on it.

Do not modify `.opencode/**`, `AGENTS.md`, or `skills/**`.

### Runtime enforcement

Determine whether:

- Citation verification actually runs on the real panel-report ingestion path.
- Correlation warnings actually reach the panel evidence ledger or equivalent report.
- A panel dispatch can bypass either check.
- Failed verification is visible to the operator.
- Warning-only behavior remains distinct from deterministic rejection.

Do not claim runtime enforcement based on unit tests alone.

If the actual OpenCode dispatch path cannot be changed within the authorization boundaries, preserve the proposed integration and report the remaining governance gap.

## 8. OBJECTIVE E — FINAL REVIEW PACKET

Prepare a consolidated review packet grouped by mission folder.

Include:

- Original mission.
- Original final report.
- New implementation.
- Tests.
- Calibration fixtures.
- Session exports.
- Proposed and applied patches.
- Evidence logs.
- Artifact hashes.
- Exact source line references.
- Git status before and after.
- Test results.
- Remaining owner actions.

Preserve historical evidence.

Do not delete old mission folders or replace earlier reports with a consolidated summary.

The review packet must distinguish:

- Existing work.
- Newly implemented work.
- Previously proposed work.
- Newly applied integration.
- Tests actually executed.
- Tests not executed.
- Owner-only actions.
- Remaining NOT ESTABLISHED claims.

## 9. COMMIT AND PUSH AUTHORIZATION

The user explicitly authorizes committing and pushing the completed panel-upgrade work after all preceding acceptance requirements have been satisfied.

This includes relevant panel-upgrade artifacts from earlier mission folders, not just files created in this mission.

It does not include unrelated repository changes or the independent OAEP pilot.

### Pre-commit requirements

Before staging:

1. Inspect the complete final Git status.
2. Identify every panel-upgrade file to include.
3. Identify every unrelated modified or untracked file to exclude.
4. Review complete diffs for all changed tracked files.
5. Review all new files intended for inclusion.
6. Check for secrets, credentials, tokens, private keys, and sensitive local data without printing any secret values.
7. Confirm protected paths were not modified.
8. Run the required test suite.
9. Run applicable static checks.
10. Confirm the evaluator-boundary status is accurately reported.
11. Confirm no model-calibration results are claimed without valid blind access.
12. Generate the final artifact-hash inventory.

If any acceptance requirement fails, do not commit incomplete or misleading work.
Report the blocker and preserve the work.

### Staging requirements

Stage only explicitly reviewed panel-upgrade files.

Do not use blanket staging.

Record the exact staged file list.

Inspect the staged diff independently.

Confirm no unrelated changes or protected files have entered the index.

If an unrelated user change is present, leave it untouched and unstaged.

### Commit requirements

Once all acceptance requirements pass:

- Verify current branch.
- Verify Git author and committer identity.
- Review the staged diff.
- Create a descriptive commit identifying the panel calibration security and close-out work.
- Record the full commit SHA.
- Record the committed file list.
- Record the post-commit Git status.

Do not amend existing commits.

Do not rewrite history.

Do not create a commit that claims blind calibration was completed if it was not.

### Push requirements

Before pushing:

1. Verify the configured remote and upstream.
2. Verify the current branch is the intended branch.
3. Verify the remote destination.
4. Check whether the remote contains new commits that are not present locally.
5. Confirm the local commit is a normal fast-forward update.
6. Confirm the push does not require force or history rewriting.

Push only the verified current branch to its configured upstream.

Never use `--force` or `--force-with-lease`.

If the upstream is missing, ambiguous, or has diverged, STOP and report the exact condition. Do not guess a remote or branch.

If authentication fails, do not request or expose credentials. Report the failure.

After a successful push, verify the remote branch contains the new commit.

Report the remote name, branch, commit SHA, and verification evidence.

## 10. FINAL ACCEPTANCE CRITERIA

The mission may report successful close-out only when:

- The evaluator boundary has been independently enforced and tested, or its status is explicitly marked NOT ESTABLISHED with owner actions identified.
- Semantic-support hints are implemented and correctly labeled as heuristics.
- A repeated-trial protocol is documented.
- No blind calibration is claimed without a verified boundary.
- Previous panel work has been reviewed and preserved.
- Any integration changes have actual runtime-path evidence.
- Tests and static checks have exact recorded results.
- The final review packet is complete.
- Only reviewed panel files are committed.
- The intended remote branch contains the resulting commit.
- No unrelated changes were included.
- No destructive Git operations occurred.

If owner-only actions prevent full acceptance, do not manufacture success. Commit and push only the independently complete, safe panel work if all commit gates pass, and clearly identify the unfinished work.

## 11. FINAL REPORT

Begin with a verdict.

Report:

1. Evaluator boundary status.
2. Whether Windows identity and ACL enforcement was independently tested.
3. Semantic-support heuristic behavior and limitations.
4. Calibration protocol and whether any trials actually ran.
5. Citation and correlation integration status.
6. Exact test results.
7. Model dispatch identities and session IDs where applicable.
8. Previous panel work preserved.
9. Protected-file changes, if any, and their authorization.
10. Remaining governance gaps.
11. Exact evidence paths and hashes.
12. Exact staged file list.
13. Commit SHA.
14. Remote and branch.
15. Push verification.
16. Final Git status.

Use these labels:

- **PROVEN**
- **SUPPORTED**
- **NOT ESTABLISHED**
- **GOVERNANCE GAP**
- **REQUIRES OWNER ACTION/AUTHORIZATION**

Never describe planned, mocked, or unexecuted behavior as proven.

Never claim that a push succeeded without remote verification.

## COMPLETION PRINCIPLE

Models propose. Deterministic systems authorize. Models execute. Deterministic systems verify.

Preserve evidence, preserve history, protect unrelated work, and close out the completed panel work with a verified commit and push.
