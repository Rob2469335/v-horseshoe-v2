# Independent Evaluator Boundary — Design

**Status:** DESIGN + UNIT TESTS. The Windows identity/ACL boundary is **NOT ESTABLISHED**;
no account or ACL was created/changed. `NOT ESTABLISHED — REQUIRES OWNER ACTION`.

## Identity and access model

| Principal | Answer-key directory | Submission directory | Audit file |
|---|---|---|---|
| Reviewer/agent user | **deny read/list/write** | write submissions only | no read |
| Evaluator low-privilege identity | read only | read submissions | append-only write |
| SYSTEM/Administrators | full | full | full |

The boundary is enforced by Windows identity + filesystem ACLs, not by process name,
environment variables, prompt instructions, or filenames. The setup script refuses to run
from an OpenCode session and refuses to create accounts automatically; the owner must
create the low-privilege evaluator identity separately.

## Artifacts

- `evaluator.py` — evaluator process logic. Loads the key internally, validates fixture
  identity, scores finding IDs, returns counts/score only, appends an audit row with the
  submission hash, submitter/evaluator identity, model, and score. It never returns key
  contents, defect IDs, or paths beyond the audit path.
- `scripts/Setup-EvaluatorBoundary.ps1` — owner-run, dry-run default; requires
  `-Execute -OwnerApproved` + elevation; refuses missing identities; backs up the key ACL;
  applies key/submission ACLs; no credentials/token handling; no account creation.
- `tests/test_panel_evaluator_boundary.py` — unit tests for scoring, identity rejection,
  malformed-key redaction, data preservation, and setup-script static checks; four ACL tests
  are skipped unless `OAEP_EVALUATOR_ACL_TEST=1` and must be run from the relevant Windows
  identities by the owner.

## Submission interface

1. Reviewer writes a JSON submission to the submission directory:
   `{"submitter_identity": "...", "model": "...", "fixture": "...", "finding_ids": [...]}`.
2. Evaluator reads the submission and answer key (under its identity), validates the
   fixture and submitted identity, scores, writes the audit row, and returns only counts /
   score / label. It must not return defect IDs that were missed (that would leak answers).
3. Unauthorized/missing submitter identity or fixture mismatch is rejected before scoring.
4. Key parse errors return a generic `answer key unavailable` with no content/path detail.

## Non-disclosure requirements

The evaluator must not emit key material through stdout, stderr, logs, exception traces,
temporary files, debug output, tool responses, or shared work directories. Unit tests assert
that malformed-key errors and scoring output do not contain key content. This is a code-level
check, not proof of the OS boundary.

## Owner setup / rollback

- Owner creates the evaluator identity separately (no automatic account creation).
- Run the script with `-Execute -OwnerApproved` from an elevated owner shell after reviewing
  the dry-run.
- Script saves the key ACL (`icacls /save`) before changes; rollback restores that ACL with
  `icacls /restore` and removes only pilot-created directories/ACL changes, never user data.
- Recovery: restore ACL backup, stop the evaluator process, and re-run only after a fresh
  ACL verification.

## Acceptance tests

| # | Test | Status |
|---|---|---|
| 1 | Reviewer cannot read key | Prepared, **SKIPPED** (owner-run identity/ACL) |
| 2 | Reviewer cannot list key directory | Prepared, **SKIPPED** |
| 3 | Reviewer cannot overwrite key | Prepared, **SKIPPED** |
| 4 | Evaluator can read key/score | Prepared, **SKIPPED** |
| 5 | Evaluator scoring | Unit test **PASSED** |
| 6 | Output does not disclose key | Unit test **PASSED** |
| 7 | Logs/errors do not disclose key | Unit test **PASSED** |
| 8 | Unauthorized submission rejected | Unit test **PASSED** |
| 9 | Setup dry-run makes no changes | Static check **PASSED**; dry-run not executed |
| 10 | Existing user data preserved | Unit test **PASSED** |

Mocked/unit tests do not establish the Windows boundary. Do not run models on hidden
calibration fixtures until the owner executes the ACL setup and the four identity tests pass.

## Limitations / governance gaps

- No Windows account/ACL was created or verified in this mission.
- The evaluator module accepts a configured submitter identity; a model or same-user process
  could spoof the string. Only the OS identity/ACL boundary is authoritative.
- No signed submission channel; the submission directory ACL is the control.
- Audit integrity is append-only JSONL; external anchoring is not implemented.
- The setup script cannot prove it was run by a human; no reliable agent-shell detection is
  claimed.
