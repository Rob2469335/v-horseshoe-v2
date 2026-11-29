# opencode maintenance tools (tools/opencode-maint/)

Operational tooling for autonomous missions in this repository. Nothing here is
runtime platform code; these are operator-side gates and maintenance harnesses.

## THE PREFLIGHT-FIRST RULE (operator platform mandate)

> **PREFLIGHT FIRST** — every mission runs `capability_preflight` before any
> implementation; the research gate enforces this transition dependency; the
> preflight verdict is a required input artifact to the gate journal.

Authority: the operator's permanent research-first / preflight-first platform
rule (AGENTS.md, round-7 research-gate workstream) plus this repo's own tooling
— `tools/opencode-maint/capability_preflight/preflight.py` and
`tools/opencode-maint/research_gate/research_gate.py`.

Concretely, the research gate's journal lifecycle is

    MISSION_CREATED -> PREFLIGHTED -> PLAN -> RESEARCH -> RECONCILED
        -> AUTHORIZED -> EXECUTING -> VERIFIED

and the **PREFLIGHTED** transition is not optional documentation: it is the
only legal first step after mission creation, it refuses any other ordering,
and a journal that shows activity (PLAN or later) without a PREFLIGHTED record
is refused for every further transition AND flagged by `verify_chain` on
restart/resume. The preflight verdict artifact (JSON with `ready`, `probes`,
`ran_at`) must exist on disk at transition time and its sha256 is recorded in
the journal; a `ready:false` verdict is still accepted as a recorded boundary.

## Components

| Tool | Purpose |
|---|---|
| `capability_preflight/` | Capability enumeration + harmless probes; refuses "ready" until required probes PASS; adds the `gate_chain` probe (research-gate journal chain present/valid). |
| `research_gate/` | Deterministic, fail-closed journal state machine enforcing the preflight-first + researcher-first lifecycle on disk; see its module docstring. |
| `watchdog.py` / `apply.py` / `stage_http_get.py` | Maintenance harnesses (see `manifest.json`). |