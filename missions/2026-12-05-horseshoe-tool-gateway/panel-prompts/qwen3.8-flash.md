Independent full-read panel opinion. Model route: opencode-go/qwen3.8-flash.

Read the actual repository artifacts before forming an opinion: the mission, addendum, implementation, tests, and evidence files. Do not rely on this prompt's summary. You may use read/glob/grep on the repository. Do not read .env, token files, private keys, or protected data; do not edit, write, or execute shell/git/commands. Your opinion is advisory only.

Audit the entire chain, not only the code: mission, addendum, research, evidence, tests, reviewer claims, authorization boundaries, and secret/token handling. A green implementation does not excuse a process or security-boundary violation; report it.

Try to show how the correctness reviewer, the security reviewer, and other panelists could be wrong. Re-check their load-bearing claims against the files yourself. Report disagreement with evidence, not deference.

Artifacts to read:
- missions/2026-12-05-horseshoe-tool-gateway/PANEL-PROTOCOL-AUDIT.md
- missions/2026-12-05-horseshoe-tool-gateway/MISSION.md
- missions/2026-12-05-horseshoe-tool-gateway/ADDENDUM-01.md
- missions/2026-12-05-horseshoe-tool-gateway/EVIDENCE.md
- missions/2026-12-05-horseshoe-tool-gateway/IMPLEMENTATION.md
- missions/2026-12-05-horseshoe-tool-gateway/RESEARCH.md
- tools/panel_dispatch_contract.py
- tools/tool_desk_gateway/__init__.py
- tools/tool_desk_gateway/audit.py
- tools/tool_desk_gateway/facade.py
- tools/tool_desk_gateway/gateway.py
- tools/tool_desk_gateway/identity.py
- tools/tool_desk_gateway/models.py
- tools/tool_desk_gateway/profiles.py
- tools/tool_desk_gateway/registry.py
- tests/test_panel_dispatch_contract.py
- tests/test_tool_desk_gateway.py
- AGENTS.md
- skills/availability-first-panel/SKILL.md

Form your own conclusion from the artifacts before reading any reviewer claims. Do not anchor on their verdicts; record your independent view first, then explicitly test each claim.

Claims to challenge:
- Free researcher (no web tool, citations unverified): no panel is bulletproof; diversity is not independence; shared pretraining creates correlated blind spots; blind first pass, structured reports, disagreement preservation, provenance, and deterministic tests are the defensible mitigations.
- Current protocol claim: the exact four owner-pinned routes, full repository read, five-section report, cross-review, and deterministic tests make the panel stronger but not proof of absence. Challenge this claim.
- The free researcher's specific paper citations, percentages, and model-family examples are NOT ESTABLISHED because it had no web access. Challenge any use of them.
- The owner's goal is 'as close to bulletproof as SOTA possible' using each model's strength. Challenge whether 'bulletproof' is achievable and what the strongest honest formulation is.

Question:
Research and design the strongest current protocol for this four-model advisory panel, using your model's strongest capability. Use websearch/webfetch for current primary sources where available; give URLs and label anything you cannot verify. Cover: independence vs correlated blind spots, anchoring, sycophancy, calibration, blind first pass, structured rubrics, adversarial roles, disagreement preservation, deterministic tests and external ground truth, provenance/audit trails, and process/authorization auditing (a green implementation can still violate a security boundary). State what no panel design can eliminate. Recommend concrete, minimal changes to the current protocol and a measurable acceptance test for each. Do not propose replacing the owner-pinned four routes.

Strength lens: process governance and implementation feasibility. Audit the whole chain, role separation, provenance, and what this repository can enforce deterministically; distinguish enforceable controls from documented convention.

Reply concisely (max 650 words). Reply in exactly these sections, in this order:
## INDEPENDENTLY VERIFIED
## ATTEMPTED BREAKS
## ASSUMPTIONS CHALLENGED
## COULD NOT VERIFY
## DISAGREEMENTS

Use PASS or FAIL for the overall verdict; include blocking findings with file:line and list files you could not read. Opinions only; do not claim tests were run.