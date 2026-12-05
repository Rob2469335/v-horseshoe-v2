# Horseshoe Tool Gateway — Independent Opinion Panel

You are one of exactly four independent Go Opinion Panel members. Read **only this
packet**. Do not read repository files, logs, credentials, or private data. Do not run
commands or edits. Panel participation is opinions only: no implementation, write,
authorization, or commit authority.

## Design under review

A standalone, fail-closed, **read-only** tool-desk gateway (Python library) over the
existing scoped execution route. It exposes exactly three tools:

- `search_capabilities(query, limit)` — read-only capability catalog rows.
- `describe_capability(id)` — pinned schema/classification.
- `call_readonly_capability(id, arguments)` — the only execution path.

Constraints already fixed by the owner:

1. Identity must come from a trusted authenticated execution context. The model never
   supplies identity; model-supplied/forged identity is denied. The production
   platform may lack a trustworthy identity source; if so, the result must be
   `GOVERNANCE GAP — TRUSTED AGENT IDENTITY NOT ESTABLISHED`, not a workaround.
2. Only the `read-only` capability class is callable. Mutating, external-write, and
   agent-launching capabilities are absolutely denied.
3. Audit-before-execute is mandatory: a durable record with authenticated identity,
   capability ID, classification, decision, timestamp, and unique correlation ID must be
   persisted **and independently verified** before the underlying capability is invoked.
   Any audit write/verification failure denies, with no invocation.
4. Unknown capability, missing classification, and stale registration fail closed.
5. Role-specific profiles contain 3–10 appropriate read-only tools per role; the entire
   surface is not exposed.
6. The gateway is a facade over the existing scoped execution route; it must not create a
   parallel authorization system.
7. Required negative tests: missing identity, forged/model-supplied identity, missing
   classification, stale registration, denied mutation, denied external write, denied
   agent launch, audit write failure, audit verification failure, and no underlying call
   after any denial.
8. Backend isolation is `NOT ESTABLISHED` until token isolation and backend access
   restrictions are actually implemented and independently verified.

## Panel question

Independently assess this design and answer:

1. Is the trusted-identity boundary correctly separated from model input? What concrete
   failure modes or bypasses remain?
2. Is audit-before-execute with durable write + independent read-back sufficient? What
   must be tested to prove ordering and tamper resistance?
3. Is a read-only-only gateway actually safe, or does read-only plus egress still create a
   data-loss channel? What policy should bound it?
4. What should role profiles contain, and what is the failure risk of profile drift?
5. What are the strongest objections, residual `NOT ESTABLISHED` items, and the smallest
   coherent implementation/test set?
6. Which claims must not be made without a live trusted identity source or independent
   backend verification?

Return at most 900 words, with `PROVEN`, `SUPPORTED`, `INFERRED`, or `NOT ESTABLISHED`
labels. No implementation. No consensus-by-agreement. Agreement is not proof.
