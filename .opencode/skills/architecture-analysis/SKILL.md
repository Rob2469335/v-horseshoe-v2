---
name: Architecture analysis
description: How to compare design options and choose the smallest coherent change before committing to an approach
---

## Steps

1. **State the constraint set** — authority document, acceptance criteria, compatibility floor, blast radius, reversibility.
2. **Enumerate real alternatives** — at least two that a different engineer would actually choose. Cosmetic variants of one design do not count.
3. **Compare on fixed dimensions** — authority fit, scope, risk, architectural consequence, failure modes, migration cost, reversibility, test cost.
4. **Reject explicitly** — for each discarded option, one line saying which dimension killed it.
5. **Pick the smallest coherent option** that satisfies authority and the acceptance criteria. "Smaller" is not "stop early": the change must be complete end to end.
6. **List failure modes** — what breaks, how it is detected, whether it fails open or closed.
7. **Name rollback** — the exact revert, and whether revert restores prior behaviour with no residual state.

## Checks

- Reuse an existing abstraction before adding one: `grep` for the concept first.
- Name what the change makes impossible, not only what it adds.
- Prefer one mechanism over two; two mechanisms diverge under maintenance.
- If a wrong choice is expensive to undo, compare before writing code, not after.

## Output format

```markdown
## Options
| option | authority fit | scope | risk | reversible | verdict |

## Chosen
one paragraph, why this and not the runner-up

## Smallest coherent change
files, ordered steps, what stays untouched

## Failure modes
| mode | detected by | fails open/closed |

## Rollback
exact steps

## Proof
tests that fail before and pass after; what they do NOT prove
```
