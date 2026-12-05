Independent full-read panel opinion. Model route: opencode-go/mimo-v2.6-flash.

Read the actual repository artifacts before forming an opinion: the mission, addendum, implementation, tests, and evidence files. Do not rely on this prompt's summary. You may use read/glob/grep on the repository. Do not read .env, token files, private keys, or protected data; do not edit, write, or execute shell/git/commands. Your opinion is advisory only.

Audit the entire chain, not only the code: mission, addendum, research, evidence, tests, reviewer claims, authorization boundaries, and secret/token handling. A green implementation does not excuse a process or security-boundary violation; report it.

Try to show how the correctness reviewer, the security reviewer, and other panelists could be wrong. Re-check their load-bearing claims against the files yourself. Report disagreement with evidence, not deference.

Artifacts to read:
- missions/2026-12-05-horseshoe-tool-gateway/MISSION.md
- missions/2026-12-05-horseshoe-tool-gateway/ADDENDUM-01.md
- missions/2026-12-05-horseshoe-tool-gateway/IMPLEMENTATION.md
- missions/2026-12-05-horseshoe-tool-gateway/RESEARCH.md
- tools/tool_desk_gateway/gateway.py
- tools/tool_desk_gateway/audit.py
- tools/tool_desk_gateway/facade.py
- tools/tool_desk_gateway/identity.py
- tools/tool_desk_gateway/models.py
- tools/tool_desk_gateway/profiles.py
- tools/tool_desk_gateway/profiles.json
- tools/tool_desk_gateway/registry.py
- tests/test_tool_desk_gateway.py
- tools/panel_dispatch_contract.py
- tests/test_panel_dispatch_contract.py
- AGENTS.md
- skills/availability-first-panel/SKILL.md

Form your own conclusion from the artifacts before reading any reviewer claims. Do not anchor on their verdicts; record your independent view first, then explicitly test each claim.

Claims to challenge:
- No prior reviewer claims were supplied. Challenge the mission's own assumptions and any claim you cannot verify.

Question:
This is a blind first pass: no reviewer verdicts or prior panel conclusions are provided. Independently research and design the strongest defensible SOTA protocol for a four-model advisory engineering-review panel. Use websearch/webfetch for current primary sources where available; give URLs and label anything unverified. Cover independence vs correlated blind spots, anchoring, sycophancy, calibration, blind first pass, structured rubrics, adversarial roles, disagreement preservation, deterministic tests and external ground truth, provenance, and process/authorization auditing. State what no panel can eliminate. Recommend concrete minimal changes and a measurable acceptance test for each. The owner's target is 'as close to bulletproof as SOTA possible.' Do not claim a numeric percentage (e.g. 99%) unless you define the measurement, the benchmark, and the evidence that supports it. Do not propose replacing the owner-pinned four routes.

Strength lens: empirical measurement. Define the benchmark, seeded defects, recall/overlap metrics, and the evidence needed before any percentage claim.

Reply concisely (max 700 words). Reply in exactly these sections, in this order:
## INDEPENDENTLY VERIFIED
## ATTEMPTED BREAKS
## ASSUMPTIONS CHALLENGED
## COULD NOT VERIFY
## DISAGREEMENTS

Use PASS or FAIL for the overall verdict; include blocking findings with file:line and list files you could not read. Opinions only; do not claim tests were run.