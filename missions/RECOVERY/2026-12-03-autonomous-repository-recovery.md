# OAEP SOTA MISSION
## Autonomous Repository Recovery, Fleet-Assisted Repair, Verification & Controlled Commits

**Mission date:** 2026-12-03  
**Target repository:** `C:\Users\rober\Projects\v-horseshoe-v2`  
**Expected branch:** `agent/s8-build-policy-v2`  
**Known baseline HEAD:** `26a29e246bd7496c83f273aef56696e0aa63ec32`  
**Archive destination:** `C:\Users\rober\Projects\_oaep-archive\2026-12-03\`

---

# 0. MANDATE AND AUTHORITY

You are authorized to autonomously execute this repository recovery mission from initial preservation through implementation, testing, independent review, explicit staging, and local Git commits.

Do not stop to request routine owner decisions that this mission already resolves. Do not return a recommendation instead of performing an authorized action. Do not wait for approval between ordinary research, implementation, testing, review, archival, quarantine, and commit steps.

Use the configured OAEP/Horseshoe capabilities and agent fleet. Delegate independent work in parallel where practical. Keep a clear record of every participating agent, actual session ID, task, result, and evidence.

The objective is to recover the repository into a coherent, reproducible, security-reviewed state while preserving all existing work and historical evidence.

## 0.1 First action — save this mission

Your first and only initial action is to save this entire supplied mission document into the actual target repository.

Before doing anything else:

1. Save the complete document as a UTF-8 mission file under the repository's existing mission convention. If no suitable convention exists, use `missions/RECOVERY/2026-12-03-autonomous-repository-recovery.md`.
2. Read the saved file back.
3. Verify that it is complete and byte-for-byte identical to the supplied mission.
4. Calculate its UTF-8 byte size and full SHA-256.
5. Record the absolute path, repository-relative path, repository identity, branch, and HEAD.
6. Report those facts in the mission execution record.

After successful verification, proceed autonomously. **Do not wait for another owner confirmation.** This mission itself grants the authority described below.

If the save or verification fails, stop and report the exact failure. Do not perform any other action first.

## 0.2 Authorized work

Within the target repository and the archive destination specified here, you are authorized to:

- Inspect all tracked, modified, deleted, and untracked files.
- Read repository history, configuration, source, tests, logs, and existing mission/evidence artifacts.
- Use shell, Git read operations, Python, PowerShell, test runners, static analyzers, scanners, and available Horseshoe tools.
- Discover and use configured agents, MCP capabilities, and relevant integrations.
- Delegate independent research, implementation, testing, and review tasks.
- Repair broken committed-HEAD dependencies and application import paths.
- Correct defects within the identified recovery scope.
- Create manifests, reports, test fixtures, and supporting evidence.
- Create the approved archive structure and copy verified preservation material into it.
- Quarantine the exact approved candidate paths after archive and hash verification.
- Stage explicitly classified and reviewed paths.
- Create local Git commits in logically separated groups after the applicable acceptance gates pass.
- Amend mission evidence with dated findings and decisions.
- Run regression, security, integration, and clean-checkout verification.
- Use the four designated Go panel models for advisory review when useful.

Do not ask for routine permission to run a test, inspect a file, delegate an independent task, or perform a repair that falls within this mandate.

## 0.3 Non-authorized operations

The following remain prohibited:

- `git reset`, `git clean`, `git rebase`, `git stash`, force operations, history rewriting, or destructive branch replacement.
- Force-pushing or pushing any branch or tag.
- Deleting the protective temporary backup.
- Deleting source evidence or raw evidence exports.
- Overwriting existing archive files or manifests without verified duplicate-safe handling.
- Moving any file before its destination copy has been verified.
- Committing secrets, credentials, private keys, tokens, personal data, or sensitive host-specific data.
- Weakening token, ACL, authorization, signature, HMAC, or other security controls to make tests pass.
- Broadening agent permissions with wildcard grants or bypassing the configured delegation policy.
- Changing free/paid route policy, competition eligibility, or dispatch-gate policy under this mission.
- Modifying the four Zen agent files under this mission. Their repair remains the separate Mission 1.
- Claiming production readiness, complete recovery, or a successful runtime lifecycle from import tests alone.

If an operation falls outside this mandate, preserve the relevant evidence and record `REQUIRES OWNER AUTHORIZATION`. Continue all other independent work.

---

# 1. OPERATING PRINCIPLES

Apply these principles throughout:

**Models propose. Deterministic systems authorize. Models execute. Deterministic systems verify.**

**Administrator ≠ Governance Authority.**

Use the research-first sequence:

`DETECT → RESEARCHER → RECONCILE → REPAIR → TEST → REVIEW → EVIDENCE`

Evidence, not model consensus, determines acceptance.

Use these labels consistently:

- `PROVEN`
- `SUPPORTED`
- `NOT ESTABLISHED`
- `GOVERNANCE GAP`
- `REQUIRES OWNER ACTION`
- `REQUIRES OWNER AUTHORIZATION`

Distinguish:
- Source-level behavior from runtime behavior.
- Startup import closure from request-time import closure.
- Tests passing from production paths being exercised.
- Architecture-only capability from proven-in-practice capability.
- Advisory model agreement from independent verification.
- A successful local commit from a verified clean checkout.

Never overwrite an original attempt or erase contradictory evidence. Preserve the original and append the correction, explanation, and verification record.

---

# 2. REPOSITORY PRESERVATION BASELINE

Immediately after saving this mission:

1. Re-identify the repository, branch, HEAD, upstream, and working-tree state.
2. Capture complete `git status --porcelain=v2`, including untracked paths.
3. Record tracked modifications, staged paths, deletions, untracked paths, ignored paths, and relevant Git configuration.
4. Compare the new inventory with the previous reported baseline:
   - Approximately 670 porcelain entries.
   - 127 modified.
   - 15 deleted.
   - 528 untracked.
   - 4,041 total classified files.
   - Approximately 279.76 MB of dirty data.
5. Do not assume those figures remain current. Recompute them.
6. Hash all relevant baseline manifests and evidence artifacts.
7. Preserve the original HEAD and all existing working-tree content.

Create a timestamped baseline record. Do not stage anything at this point.

If new changes appeared since the previous baseline, preserve and classify them before proceeding.

---

# 3. PROTECTIVE BACKUP AND DURABLE ARCHIVE

The existing temporary backup is reported at:

`%TEMP%\opencode\baseline-2026-12-03\backup\`

It reportedly contains 4,041 files, approximately 279.76 MB, with zero copy failures and a `backup-manifest.csv`. Four sampled source/copy hashes reportedly matched.

Treat these as prior reported facts until independently verified.

## 3.1 Verify the existing backup

- Confirm the actual directory and manifest exist.
- Reconcile the manifest against the current repository inventory.
- Verify file counts, relative paths, sizes, and hashes.
- Identify missing, extra, changed, or duplicate entries.
- Do not delete or alter the temporary backup.

## 3.2 Create the durable archive

Use the authorized destination:

`C:\Users\rober\Projects\_oaep-archive\2026-12-03\`

Before writing:
- Verify the destination is outside the target Git worktree.
- Verify it does not resolve through a junction, symlink, or other path redirection into the repository.
- Inspect for pre-existing content.
- Never overwrite an existing file.
- Use duplicate-safe destination handling and record any collision.

Create this structure:

- `baseline\` — preserved repository baseline, retaining relative paths.
- `quarantine\` — quarantined artifacts, retaining original relative paths.
- `manifests\` — backup, evidence, classification, quarantine, closure, and verification manifests.
- `reports\` — research, test, security, review, and commit reports.

Copy the protective backup into `baseline\`. Verify every copied file against its source using SHA-256. Record failures and mismatches. A mismatch means the affected source must remain untouched.

The archive is on the same physical volume as the repository. Report this honestly: it is a durable organizational copy, not independent disaster-recovery redundancy.

Retain the original temporary backup. Do not remove it.

---

# 4. EVIDENCE MANIFEST AND RAW EVIDENCE POLICY

Reconcile:

`%TEMP%\opencode\baseline-2026-12-03\evidence-manifest-draft.csv`

The draft reportedly contains 4,041 rows. Recalculate and verify its contents rather than assuming it is correct.

The final manifest must identify, at minimum:

- Original relative path.
- Original absolute path where appropriate.
- File classification.
- Original size.
- SHA-256.
- Archive destination.
- Archive-copy verification result.
- Git disposition.
- Reason for exclusion, quarantine, preservation, or commit.
- Reviewer status.
- Any unresolved issue.

Raw session exports, review bundles, and bulky evidence are to be preserved in the archive and excluded from ordinary Git commits. Commit a suitable evidence index/manifest, not the raw bulk.

Do not remove original evidence merely because a manifest exists.

Every claim in the final report must point to inspectable evidence.

---

# 5. QUARANTINE AND FILE DISPOSITION

The previous classification identified:

- 201 root-level debris candidates.
- 383 `.opencode` scratch and backup candidates.
- 581 approved quarantine candidates after holding back three paths.
- 912 `.opencode/evidence/` session exports for evidence archival.
- 25 review bundles for evidence archival.
- One mission record for evidence archival.
- 61 active configuration paths requiring review.
- Six `.opencode/_loop_probe/` paths requiring owner decision.

These are reported figures, not an immutable path list. Rebuild the exact path inventory and hash it before acting.

## 5.1 Approved quarantine candidates

The exact 581 previously classified candidate paths may be quarantined, subject to all of these gates:

1. Reconfirm each exact path and classification.
2. Recompute the source SHA-256 immediately before copying.
3. Copy it to the corresponding location under `quarantine\`.
4. Verify the destination SHA-256 and size.
5. Record source and destination paths and hashes.
6. Only after verified archival may the source be removed from the working tree.
7. Preserve the original file in the archive.
8. Do not use broad wildcard deletion or directory-wide cleanup.
9. If a path changed, gained new content, or no longer matches its classification, hold it for reclassification.

No mismatch or uncertainty may be resolved by deleting the source.

## 5.2 Mandatory holdbacks

Do not automatically quarantine:

- `v/` — two files.
- `utf8` — one file.
- `.rob/` — ten agent configurations.
- `oc_exec/` — ten paths.
- `.opencode/_loop_probe/` — six paths.

Preserve these in place and record `OWNER_DECISION` or `REQUIRES OWNER ACTION`.

## 5.3 Active configuration

Review active `.opencode` configuration individually.

Preserve `.opencode/_probe/`. Existing tests reportedly assert the presence of:

- `.opencode/_probe/permprobe.md`
- `.opencode/_probe/synthetic.env`

Review the contents and confirm that any environment values are synthetic, non-secret test values. Run secret scanning before staging. Preserve the directory and its intended test function.

Do not commit all active configuration merely because it is active. Review each file's provenance, dependencies, permissions, security implications, and purpose.

---

# 6. SECURITY SCANNING AND TOOL USE

Run Gitleaks before staging any path.

There are six previously reported filename-shaped hits. Inspect and adjudicate each hit against file content. Do not dismiss a finding based only on its filename or a model's assertion.

Preserve:
- Full command.
- Tool version.
- Exit code.
- Full or safely redacted output.
- Output hash.
- Finding disposition.
- Reviewer and evidence.

Never include secret values in mission reports or training evidence.

Use applicable installed tools, including:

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

Use them where relevant. If a tool is unavailable or blocked, record the exact reason and do not bypass its security boundary.

Local Semgrep was previously blocked. Do not bypass that restriction.

Run dependency and supply-chain checks against the actual files being considered for commit. Record tool versions, scope, output, exit codes, and hashes.

No suspect file may be staged until its findings have been adjudicated.

---

# 7. CLEAN-HEAD APPLICATION RESTORATION

The committed HEAD reportedly fails clean-export imports.

A previous clean export of 1,764 tracked files produced:

`ModuleNotFoundError: No module named 'swarm_os.api.evidence'`

The following modules were reported missing from HEAD:

- `swarm_os/api/evidence.py`
- `swarm_os/services/evidence_store.py`
- `swarm_os/services/control_plane/universal_router.py`

The application import path reportedly reaches `swarm_os.api.routes` through `swarm_os/app/main.py:776`.

Independently reproduce this failure from a clean export of the original HEAD.

## 7.1 Derive the real dependency closure

Do not assume the three modules above are the entire fix.

Derive and document:

1. Startup import closure.
2. Request-time import closure.
3. Relevant service and runtime dependencies.
4. Tests needed to prove the repaired behavior.
5. Dependencies introduced by modified modules.

The previous investigation identified:
- Modified `dependencies.py`: approximately +382/−18 across eight hunks.
- Modified `schemas.py`: approximately +8 in one hunk.
- Untracked modules needed for portions of the closure.
- `universal_router.py` as a lazy import in `routes.py` around line 698.
- A module-level dependency from modified `orchestrator.py`.

Recompute exact diffs and closure from the current tree.

## 7.2 `dependencies.py` security-sensitive change

Do not automatically bundle the entire `dependencies.py` change into a loadability-only commit.

The previous investigation identified token-scope and ACL changes.

A conditional split is authorized only if independent review establishes that it is genuinely safe and semantically separable:

1. Identify the minimum `verify_readonly_scope` restoration needed.
2. Produce a minimal diff.
3. Demonstrate clean-export imports with that minimal restoration.
4. Test the token/ACL changes independently.
5. Obtain independent security review of both sides.
6. Verify no authorization behavior is weakened.
7. Verify no intermediate commit leaves the application in an unsafe or incoherent state.

If separation is unsafe, keep the coupled changes together and label the commit accurately as a security-sensitive restoration. Do not call it a loadability-only change.

## 7.3 Restoration acceptance

A restoration commit must not be created until:

- The clean-HEAD failure is reproduced.
- The minimal dependency closure is established.
- All necessary files are identified and reviewed.
- Clean-export imports succeed.
- Relevant regression tests pass.
- Security-sensitive changes receive independent review.
- The commit does not depend on uncommitted files.
- The resulting checkout can be reproduced from committed content alone.

Successful imports are not proof of runtime behavior. Mark runtime behavior `NOT ESTABLISHED` until exercised.

---

# 8. OTHER WORKING-TREE IMPLEMENTATION AND TEST RECOVERY

Classify every remaining changed or untracked file into a concrete disposition:

- Required implementation.
- Required test.
- Active configuration.
- Documentation.
- Mission/evidence record.
- Archive-only evidence.
- Quarantine.
- Experimental/unwired implementation.
- Duplicate or obsolete artifact.
- Owner decision.

Investigate the untracked fleet-gate stack, including reported files such as:

- `fleet_router.py`
- `fleet_discovery.py`
- `free_only_enforcement.py`
- `route_evidence.py`
- `fleet_attempt_store.py`
- `tests/test_fleet_*.py`

Do not silently discard or automatically claim these are production-ready.

Previously reported evidence indicates 113 adversarial tests passed in an isolated fixture, while production wiring was not established. Determine:

- Which production call sites use the protected path.
- Whether enforcement is actually invoked.
- Whether free-route classification is route-specific.
- Whether paid or stale routes can bypass enforcement.
- Whether `observed_cost=None` is handled safely.
- Whether discovery refresh detects already-catalogued routes that have become paid or unavailable.
- Whether the implementation changes production data.
- Whether its tests are meaningful and reproducible.

If the code is useful but not production-wired, label it accurately as experimental/unwired. It may be committed only if its provenance, tests, security, and intended status are clear. Do not claim production enforcement.

Do not change the competition's free-only policy or dispatch-gate policy under this mission.

---

# 9. FOUR-MODEL GO PANEL — ADVISORY REVIEW

Use the designated panel when additional review, reconciliation, or adversarial challenge would improve the result.

The panel is fixed:

1. `opencode-go/glm-5.3-flash`
2. `opencode-go/minimax-m3.1-flash`
3. `opencode-go/mimo-v2.6-flash`
4. `opencode-go/qwen3.8-flash`

Do not substitute free researcher routes, local Qwen, paid API-metered models, or unrelated models for this designated panel.

Before dispatch:
- Verify actual served model identity.
- Verify route identity and Go subscription eligibility.
- Record allowance/usage information if exposed.
- Record timestamps and session IDs.
- Confirm the panel invocation is actually using the intended route.

Use panel members for focused, independent tasks, such as:
- Reviewing the proposed dependency closure.
- Challenging `dependencies.py` hunk separation.
- Reviewing secret and security findings.
- Reviewing archive/quarantine classification.
- Challenging test adequacy.
- Reviewing commit grouping and dependency order.

Provide each panel member the same relevant evidence when seeking independent opinions. Avoid feeding one model's conclusion as another model's evidence.

Panel output is advisory. It cannot authorize actions, override deterministic tests, dismiss security findings, or replace independent review.

If one panel route fails, record the exact failure and continue with available independent reviewers. Do not fabricate a completed panel result.

Reconcile disagreements explicitly. Preserve original reports and contradictory evidence.

---

# 10. AGENT FLEET AND PARALLEL EXECUTION

Use the actual configured OpenCode agent fleet.

Assign independent, bounded tasks to appropriate agents. Examples:

- Clean-export dependency closure research.
- `dependencies.py` security and hunk analysis.
- Gitleaks and secret adjudication.
- Archive manifest and hash reconciliation.
- Quarantine path review.
- Regression test design and execution.
- Independent commit review.

Do not delegate the same implementation task to multiple agents unless the work is intentionally independent review.

Preserve Qwen's inference slot when it is needed for local-first first-attempt work.

For each agent, record:
- Agent identity.
- Model and route.
- Actual session ID.
- Exact assigned task.
- Files or evidence inspected.
- Original attempt.
- Result.
- Verification status.
- Limitations and failures.

Do not claim an agent participated without a real session record.

Do not grant wildcard delegation permissions or bypass existing authorization boundaries. If a required agent cannot be dispatched under the existing allowlist, document the exact denial and continue with authorized agents. Allowlist repair belongs to the separate Zen mission.

---

# 11. SEPARATE ZEN AGENT MISSION

The four Zen agent files are outside this mission's implementation scope:

- `free-researcher-zen-bp`
- `free-researcher-zen-iceman`
- `free-researcher-zen-seaglass`
- `free-researcher-zen-tidepool`

Preserve their current contents unchanged during repository recovery.

They may be included in an appropriately reviewed baseline configuration commit only if their content is unchanged from the preserved baseline and passes security review. Document their known duplicate top-level `permissions` defect.

Do not:
- Repair their YAML here.
- Add agent IDs to allowlists here.
- Expand delegation to all 22 currently non-delegatable agents.
- Add wildcard grants.
- Treat Go panel model names as agent IDs.
- Change dispatch policy.

Their repair and exact-ID delegation authorization remain governed by the separate Mission 1.

---

# 12. COMMIT PLAN AND AUTHORITY

Local commits are expressly authorized by this mission, but only after the relevant gates pass.

Do not use `git add -A`.

Create explicit path lists from the final disposition manifest. Stage only reviewed, hash-verified, approved paths.

Use separate commits where practical:

## Group 0 — Preservation and evidence index
Commit a concise, accurate evidence manifest/index and relevant archive records. Exclude raw evidence bulk. Do not commit an incomplete manifest or one that claims unverified archival.

## Group 1 — Clean-checkout restoration
Commit the minimum complete dependency closure needed to restore the broken clean-HEAD application imports. Include necessary tests. Keep coupled security-sensitive changes together if separation is unsafe.

## Group 2 — Core implementation and tests
Commit reviewed implementation and regression tests that are in scope, reproducible, and not dependent on uncommitted content.

## Group 3 — Active agent/configuration baseline
Commit reviewed active configuration and preserved `.opencode/_probe/` test scaffolding where justified. Do not repair the four Zen files in this mission.

## Group 4 — Tools and documentation
Commit reviewed tooling, scripts, and documentation with accurate operational status.

## Group 5 — Archive index and final recovery report
Commit the final evidence index, classification summary, and recovery report. Do not add raw archived evidence.

Adjust grouping only when technical dependencies require it. Record why.

Before each commit:
- Confirm the exact staged path list.
- Review the complete staged diff.
- Run secret scanning against staged content.
- Check for accidental generated files, host-specific data, and secrets.
- Verify all dependencies required by the commit are included or already present in HEAD.
- Run the applicable tests.
- Have an independent reviewer inspect the staged diff.
- Record the intended commit message.

After each commit:
- Record commit hash.
- Verify committed file list.
- Verify commit diff and parent.
- Confirm no unrelated path was included.
- Re-run relevant tests.
- Confirm no source evidence was lost.

If a group fails its acceptance gate, do not commit that group. Continue independent groups where safe.

Do not push.

---

# 13. CLEAN-CHECKOUT AND INTEGRATION VERIFICATION

After the commits:

1. Export the resulting HEAD to a fresh temporary directory.
2. Verify application imports from committed files only.
3. Run the applicable test suites from the clean export.
4. Run security and dependency checks.
5. Verify configuration loading and expected agent behavior where possible.
6. Verify the repository does not depend on ignored or untracked files.
7. Verify all required runtime files are tracked.
8. Exercise relevant application startup and request paths where feasible.
9. Distinguish import success, test success, and actual runtime success.
10. Reconcile the final working tree against the original preservation baseline.

Do not clean the working tree to make the result appear tidy. Any remaining uncommitted content must be classified and preserved.

---

# 14. EVIDENCE AND REVIEW PACKET

Create a final reviewer packet under the archive's `reports\` and `manifests\` directories, with appropriate repository-side index files.

Include:

- Mission file path, byte size, and SHA-256.
- Repository identity, branch, original HEAD, and final HEAD.
- Initial and final working-tree inventories.
- Original backup and durable archive verification.
- File disposition manifest.
- Quarantine source/destination manifest.
- Evidence manifest and raw evidence archive index.
- Gitleaks results and six-hit adjudication.
- Tool versions, commands, exit codes, output hashes, and findings.
- Clean-export failure reproduction.
- Startup and request-time dependency closure.
- `dependencies.py` diff analysis and security review.
- Tests and runtime verification results.
- Agent participation and actual session IDs.
- Go panel results and disagreement reconciliation.
- Explicit staged path lists.
- Every commit hash and summary.
- Remaining uncommitted files and their disposition.
- Known defects, unresolved risks, and owner actions.

Hash the final reviewer packet and its principal artifacts.

---

# 15. ACCEPTANCE CRITERIA

The mission is not complete merely because commits exist or tests pass.

Report each criterion separately.

### Preservation
- Original working-tree state captured.
- Temporary backup preserved.
- Durable archive copied and hash-verified.
- No source removed before verified archival.
- No pre-existing archive content overwritten.

### Repository integrity
- Original HEAD preserved in history.
- No forbidden history rewrite or cleanup command used.
- Every changed path has an explicit disposition.
- No unreviewed path staged.

### Application restoration
- Clean-HEAD failure reproduced.
- Minimum dependency closure established.
- Clean-export imports succeed after restoration.
- Relevant tests pass from committed content.
- Runtime behavior separately tested or explicitly `NOT ESTABLISHED`.

### Security
- Gitleaks executed or explicitly reported blocked.
- Six filename-shaped hits adjudicated.
- No known secret committed.
- Token/ACL behavior not weakened.
- Security-sensitive changes independently reviewed.

### Fleet and panel
- Real agent session IDs preserved.
- Panel route identities verified where used.
- Advisory conclusions reconciled against deterministic evidence.
- No unauthorized allowlist or dispatch-policy changes.

### Commit integrity
- Every commit has a reviewed explicit path list.
- No unrelated files included.
- Each commit is locally verifiable.
- No push performed.

### Final state
- Fresh clean export verified.
- Remaining uncommitted content classified.
- Reviewer packet complete and hashed.
- Every unresolved item has a named status and next action.

Use `PROVEN`, `SUPPORTED`, `NOT ESTABLISHED`, `GOVERNANCE GAP`, and `REQUIRES OWNER ACTION` accurately. Never report a blanket PASS if any required criterion remains unproven.

---

# 16. EXECUTION EXPECTATIONS

Work continuously and autonomously.

When one task is blocked, continue independent tasks. When a model fails, use another authorized reviewer or deterministic method. When a test fails, investigate and repair within scope rather than merely reporting the failure. When a classification is uncertain, preserve the artifact and isolate the uncertainty instead of making a destructive guess.

Save findings as you go. Do not wait until the end to produce evidence.

Do not ask the owner to make decisions already resolved by this mission. Do not ask for permission to perform actions expressly authorized here.

Only stop for:
- A safety or security condition outside the granted authority.
- An actual destructive-risk ambiguity not resolved by this mission.
- A repository identity mismatch.
- Evidence of data loss or corruption.
- An operation requiring external authorization.
- An irreconcilable conflict that cannot be safely isolated.

At completion, provide a concise executive verdict, exact commit hashes, archive verification status, test/security evidence, unresolved risks, and the final reviewer packet location.

**The mission succeeds through verified repository recovery, preserved provenance, independently reviewed changes, and reproducible commits—not through model confidence or a claimed green status.**
