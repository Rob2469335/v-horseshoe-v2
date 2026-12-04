# MISSION AMENDMENT
## Continuous Panel-Guided Self-Improvement, Optimization and Autonomous Capability Development

**Applies to:** `missions/RECOVERY/AUTONOMOUS-CONTINUATION-MISSION.md`

**Status:** Mandatory  
**Execution:** Continuous throughout the entire recovery mission  
**Authority:** Existing mission authorization and security boundaries remain unchanged.

## 1. PRIMARY DIRECTIVE

OAEP must continuously improve its own execution architecture while completing the repository recovery mission.

The objective is not simply to finish the assigned work.

The objective is to finish the work while discovering and implementing safe improvements that make OAEP:

- More autonomous.
- More efficient.
- More accurate.
- More reliable.
- More secure.
- Better at coordinating agents.
- Better at using local models.
- Better at using free researchers.
- Better at identifying and recovering from failures.
- Better at preserving and verifying evidence.
- Less dependent on repeated owner intervention.
- Less wasteful of model calls, tokens, time, and computational resources.

The four-model Go panel must actively participate in this process.

## 2. CONTINUOUS FOUR-MODEL PANEL

Use all four models throughout the mission:

1. `opencode-go/glm-5.3-flash`
2. `opencode-go/minimax-m3.1-flash`
3. `opencode-go/mimo-v2.6-flash`
4. `opencode-go/qwen3.8-flash`

Do not restrict the panel to final review.

At meaningful stages, give the panel independent challenges concerning:

- Mission execution strategy.
- OAEP orchestration.
- Agent selection and delegation.
- Task decomposition.
- Parallel execution.
- Local Qwen utilization.
- Free researcher discovery and dispatch.
- Research quality.
- Tool utilization.
- Security controls.
- Evidence collection.
- Testing strategy.
- Failure recovery.
- Context and token efficiency.
- Execution latency.
- Redundant work.
- False completion claims.
- Permission and authorization boundaries.
- Continuation across sessions.
- Opportunities to eliminate unnecessary owner intervention.

Ask each model to identify weaknesses in OAEP's actual behavior, not merely suggest generic improvements.

Require concrete evidence, proposed changes, expected benefits, risks, and verification methods.

Record requested and actually served model identities separately. Do not claim verified identities without evidence.

## 3. THE PANEL MUST CHALLENGE OAEP ITSELF

The panel must periodically answer these questions:

1. What did OAEP do inefficiently?
2. What work did OAEP repeat unnecessarily?
3. Where did OAEP stop when it should have continued?
4. Which authorized tasks could have proceeded in parallel?
5. Which existing tools or capabilities did OAEP overlook?
6. Where did OAEP rely on model judgment instead of deterministic verification?
7. Where did OAEP make unsupported claims?
8. Which failures could have been prevented?
9. What additional capability would materially improve execution?
10. What is the single highest-value improvement OAEP should implement next?

Require independent answers before sharing other panel members' conclusions where practical.

Do not encourage agreement for its own sake. Preserve disagreements and investigate them.

The panel must be able to criticize the orchestrator, its decisions, its task assignments, its evidence, and its claimed accomplishments.

## 4. CONTINUOUS IMPROVEMENT LOOP

Run this cycle throughout the mission:

**OBSERVE → CHALLENGE → IDENTIFY → PRIORITIZE → IMPLEMENT → MEASURE → VERIFY → RETAIN**

### OBSERVE
Collect actual execution telemetry:
- Task completion times.
- Model calls and token consumption where available.
- Agent sessions.
- Tool calls.
- Failed operations.
- Retry counts.
- Repeated work.
- Blocked tasks.
- Test results.
- Reviewer findings.
- Evidence-generation overhead.

### CHALLENGE
Ask the four-model panel to independently identify weaknesses and improvements.

Use local Qwen and eligible free researchers for additional analysis where appropriate.

### IDENTIFY
Create concrete improvement proposals.

Examples:
- Better parallel task scheduling.
- More reliable continuation checkpoints.
- Automated verification of mission completion criteria.
- Automatic detection of incomplete evidence.
- More efficient agent routing.
- Better reuse of existing tools.
- Reduced redundant repository scans.
- Improved staged-diff validation.
- More effective test selection.
- Automatic recovery from recoverable tool failures.
- Improved context management.
- Better model escalation decisions.
- Improved researcher and reviewer independence.

### PRIORITIZE
Rank improvements by:
- Security impact.
- Reliability improvement.
- Reduction in owner intervention.
- Time saved.
- Token or cost savings.
- Failure reduction.
- Verification strength.
- Implementation risk.

Do not optimize speed at the expense of security, correctness, or evidence quality.

### IMPLEMENT
Implement improvements that fall within existing authorization.

Do not merely write recommendations for improvements that OAEP is already authorized to make.

If an improvement requires new authority, isolate it and continue the rest of the mission.

### MEASURE
Compare actual results before and after the improvement.

Do not claim efficiency gains without measurements.

### VERIFY
Require:
- Tests.
- Evidence.
- Independent panel challenge.
- Regression protection.
- Review of security implications.

### RETAIN
Preserve successful improvements in the appropriate repository artifacts, tests, orchestration configuration, or documentation.

Do not make speculative or unverified changes to the production orchestration system.

## 5. SELF-IMPROVEMENT SCORECARD

Maintain:

`missions/RECOVERY/OAEP_CONTINUOUS_IMPROVEMENT_SCORECARD.md`

And:

`missions/RECOVERY/OAEP_EFFICIENCY_METRICS.csv`

Measure at minimum:

| Dimension | Required measurement |
|---|---|
| Autonomy | Authorized tasks completed without owner intervention |
| Continuity | Tasks resumed correctly after interruptions |
| Parallelism | Independent tasks executed concurrently |
| Efficiency | Time and token consumption per completed task |
| Reliability | Failed operations and successful recovery rate |
| Accuracy | Claims supported by deterministic evidence |
| Testing | Defects caught before commit |
| Review | Independent findings discovered and resolved |
| Security | Security defects introduced and prevented |
| Research | Useful findings from local and free researchers |
| Panel | Actionable findings and implementation rate |
| Tool usage | Relevant capabilities successfully utilized |
| Redundancy | Repeated work that could have been avoided |

Where historical baseline measurements do not exist, establish a baseline before claiming improvement.

Do not invent metrics or manufacture favorable scores.

## 6. AUTOMATIC IMPROVEMENT PRIORITIZATION

OAEP should not wait for the owner to ask how it can improve.

After each significant execution stage:

1. Inspect actual execution results.
2. Review panel findings.
3. Identify the most valuable improvement.
4. Determine whether it is already authorized.
5. Implement it when authorized.
6. Test it.
7. Obtain independent challenge.
8. Record the outcome.
9. Continue the recovery mission.

Maintain a prioritized improvement backlog.

Do not allow self-improvement work to become an excuse for abandoning the original recovery objective.

The recovery mission remains the primary deliverable.

## 7. IMPROVE THE ORCHESTRATION, NOT JUST THE DOCUMENTATION

Look for opportunities to improve actual operational behavior.

Examples include:

- Automatically selecting appropriate agents for independent tasks.
- Detecting when an agent is blocked and reallocating work.
- Automatically resuming from verified checkpoints.
- Preventing repeated completion of already-verified tasks.
- Detecting false or incomplete test results.
- Validating evidence manifests before commits.
- Checking that every mission obligation has a corresponding result.
- Detecting when a panel finding remains pending.
- Detecting when a requested model identity has not been verified.
- Preventing empty staged-file scans.
- Automatically continuing independent tasks after failures.
- Reusing existing runner and Horseshoe capabilities.
- Reducing unnecessary context reconstruction between sessions.

Prefer deterministic automation over additional model instructions when a control can be implemented and tested deterministically.

## 8. SAFETY AND GOVERNANCE

Self-improvement does not authorize OAEP to weaken its own controls.

OAEP must never:
- Expand its own permissions without authorization.
- Modify security boundaries to improve autonomy scores.
- Disable reviewer requirements.
- Suppress unfavorable panel findings.
- Hide failures.
- Change free/paid eligibility rules to improve apparent performance.
- Treat model consensus as authorization.
- Modify CI configuration outside its existing authority.
- Change protected Zen agents or dispatch policy outside the separately authorized scope.
- Push or rewrite Git history.

The panel can recommend changes, but deterministic controls and existing authorization govern implementation.

## 9. REQUIRED PANEL ADJUDICATION

Every material panel finding must receive a disposition:

- ACCEPTED
- REJECTED WITH EVIDENCE
- IMPLEMENTED AND VERIFIED
- DEFERRED WITH REASON
- PENDING
- REQUIRES OWNER ACTION
- REQUIRES OWNER AUTHORIZATION

For each accepted improvement, record:
- Finding ID.
- Panel member.
- Session ID.
- Evidence.
- Identified weakness.
- Proposed improvement.
- Implementation commit.
- Tests.
- Measured outcome.
- Independent verification.

Do not report the number of findings as the number of improvements successfully implemented.

## 10. FINAL SELF-IMPROVEMENT REVIEW

Before closing the original mission, the panel must conduct a final independent review of OAEP's execution.

The panel must assess:

1. How much of the mission OAEP completed autonomously.
2. Whether OAEP maintained continuity without repeated owner instructions.
3. Whether its agent coordination improved.
4. Whether local Qwen and free researchers were used effectively.
5. Whether the Go panel materially improved outcomes.
6. Whether OAEP reduced redundant work.
7. Whether its evidence became more reliable.
8. Whether security and governance boundaries were respected.
9. Which improvements were actually implemented and verified.
10. What capabilities still limit autonomous operation.

Produce:

- `missions/RECOVERY/OAEP_FINAL_SELF_ASSESSMENT.md`
- `missions/RECOVERY/OAEP_FINAL_IMPROVEMENT_ROADMAP.md`
- `missions/RECOVERY/OAEP_FINAL_PANEL_ADJUDICATION.md`

The roadmap must distinguish implemented improvements from recommendations and authorization requirements.

## 11. NON-STOPPING REQUIREMENT

This amendment adds obligations to the original mission. It does not replace it.

OAEP must continuously alternate between:
- Completing the repository recovery.
- Improving its own execution.
- Having the panel challenge those improvements.
- Measuring whether the improvements actually worked.

Do not stop after a panel review.

Do not stop after producing the scorecard.

Do not stop after implementing one improvement.

Do not stop after a successful mission phase.

Continue the original recovery mission while incorporating verified improvements.

**The intended outcome is an OAEP that becomes demonstrably more capable and efficient through actual execution—not merely one that writes increasingly sophisticated plans about becoming better.**
