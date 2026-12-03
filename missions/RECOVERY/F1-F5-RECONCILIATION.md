# F1–F5 Reconciliation — current source

| ID | Finding | Status | Correct citation | Gate |
|---|---|---|---|---|
| F1 | Token file DACL not protected; writer preserves inherited loose ACL | **HISTORICALLY CLAIMED** (2026-11-23 capture); current state `NOT ESTABLISHED` | `file_acl.py:353` default `harden_dest=False`; `file_acl.py:407` preserve-SD branch; `dependencies.py:93` omits the flag | Code fix within mandate; live re-harden `REQUIRES OWNER ACTION` |
| F2 | Credential store inside agent write root, no `data/` denylist | **SUPPORTED** | `dependencies.py:27`; `filesystem.py:170-187,337-349` | Strengthening change; within mandate |
| F3 | Admin auto-minted whenever any scope missing | **PROVEN** (source) | `dependencies.py:81-93,145-149` | Security review required before Group 1 |
| F4 | Duplicate secrets resolve to highest scope; `set` iteration nondeterminism | **PROVEN** (source) | `dependencies.py:162-169,187-203` | Same |
| F5 | Tests mint live four-scope tokens into `data/`; no autouse `_TOKEN_FILE` fixture | **PROVEN** (source) | `conftest.py` has no `_TOKEN_FILE` patch; `dependencies.py:146` | Must fix before Group 1 commit |

F6–F12 exist in the security review (silent ACL downgrade, middleware any-scope,
env-overridable root, mtime cache, misleading comments) and are not blocking;
each requires a disposition row before the auth commit.

Correction accepted from the panel: F1's earlier `PROVEN` label and the
`harden_dest=False at dependencies.py:93` citation were wrong.
