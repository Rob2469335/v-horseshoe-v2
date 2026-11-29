---
name: Dependency research
description: How to establish an upstream project's real behaviour from primary sources and reconcile it with this repository
---

## Order of sources

1. **Pinned source at the installed version** — not `main`, not a blog. `pip show <pkg>` / `npm ls`, then the tagged tree.
2. **CHANGELOG / release notes** — for behaviour that changed and broke callers.
3. **Schema, types, CLI `--help`, config reference** — for what is actually accepted.
4. **Tests upstream** — they document behaviour the README forgets, including error paths.
5. **Issues/PRs** — for known defects and the version that fixes them. Secondary, label accordingly.
6. **Official docs** — only after the above, and quote the version.

## Checks

```powershell
.\.venv\Scripts\python.exe -m pip show <pkg>          # installed version
.\.venv\Scripts\python.exe -c "import x; print(x.__file__)"  # read the installed code
```

- Read the installed package source, not the docs, when they disagree. The code wins.
- Confirm the exact function signature and default at that version.
- Check whether the repo pins the version in which the behaviour exists; a different version is a different answer.

## Reconcile

- Map each upstream finding to the **call site in this repo** (`grep` the import and the call).
- State which repository machinery already solves the problem before proposing new machinery.
- Name the new trust, dependency, failure mode or complexity the technique introduces here.

## Reject

- **"Popular = applicable."** Adoption is not evidence of fit. The question is whether this repo's constraints hold.
- Model memory as a source. Cite the version and the file.
- Copying an architecture because the literature contains it. Add complexity only when the threat model or acceptance criteria demand it.
- External best practice overriding an authorized contract. On conflict: report the conflict, do not silently change the contract.

## Output format

- **Question** — the one decision external knowledge must settle.
- **Sources** — title, URL or path, version consulted.
- **Finding** — with the quoted snippet.
- **Reconciliation** — call site here, assumptions required, do they hold, gaps.
- **Label** — `PROVEN` / `SUPPORTED` / `INFERRED` / `NOT ESTABLISHED`.
- **Rejected** — options ruled out and why.
