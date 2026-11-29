---
description: Runs the acceptance tests and reports raw output; never edits files
mode: all
permissions:
  - action: "*"
    resource: "*"
    effect: deny
  - action: read
    resource: "*"
    effect: allow
  - action: read
    resource: "*.env"
    effect: deny
  - action: read
    resource: ".env"
    effect: deny
  - action: read
    resource: "*/.env"
    effect: deny
  - action: read
    resource: ".env *"
    effect: deny
  - action: read
    resource: "*/.env *"
    effect: deny
  - action: read
    resource: "*.env *"
    effect: deny
  - action: read
    resource: "*.env.*"
    effect: deny
  - action: read
    resource: "*.env.example"
    effect: allow
  - action: read
    resource: "*/.env.example"
    effect: allow
  - action: read
    resource: "C:/Users/rober/Projects/oaep-v4-remediation/platform/data"
    effect: deny
  - action: read
    resource: "C:/Users/rober/Projects/oaep-v4-remediation/platform/data/*"
    effect: deny
  - action: glob
    resource: "*"
    effect: allow
  - action: grep
    resource: "*"
    effect: allow
  - action: grep
    resource: "*.env"
    effect: deny
  - action: grep
    resource: "*.env.*"
    effect: deny
  - action: grep
    resource: "*.env.example"
    effect: allow
  - action: skill
    resource: "*"
    effect: allow
  # Shell is allowlisted, not denylisted: a denylist of mutating cmdlets was
  # defeated by [System.IO.File]::WriteAllText. Only these commands may run.
  - action: shell
    resource: "python -m ruff check*"
    effect: allow
  # Anchored: a leading `*` would match any command that merely CONTAINS this
  # substring, e.g. `cmd /c type .env "python.exe -m ruff check"`. The matcher
  # normalises `\` to `/`, so `.\.venv\Scripts\python.exe ...` matches rule 2.
  - action: shell
    resource: "C:/Users/rober/Projects/v-horseshoe-v2/.venv/Scripts/python.exe -m ruff check*"
    effect: allow
  - action: shell
    resource: "./.venv/Scripts/python.exe -m ruff check*"
    effect: allow
  - action: shell
    resource: "git status*"
    effect: allow
  - action: shell
    resource: "ruff check*"
    effect: allow
  - action: shell
    resource: "git rev-parse*"
    effect: allow
  - action: shell
    resource: "git branch --show-current*"
    effect: allow
  - action: shell
    resource: "git branch --list*"
    effect: allow
  - action: shell
    resource: "python -m pytest*"
    effect: allow
  - action: shell
    resource: "C:/Users/rober/Projects/v-horseshoe-v2/.venv/Scripts/python.exe -m pytest*"
    effect: allow
  - action: shell
    resource: "./.venv/Scripts/python.exe -m pytest*"
    effect: allow
  - action: shell
    resource: "*--fix*"
    effect: deny
  - action: shell
    resource: "*--add-noqa*"
    effect: deny
  - action: shell
    resource: "*--output*"
    effect: deny
  - action: shell
    resource: "*--junitxml*"
    effect: deny
  - action: shell
    resource: "git branch -D*"
    effect: deny
  - action: shell
    resource: "git branch -d*"
    effect: deny
  - action: edit
    resource: "*"
    effect: deny
  - action: external_directory
    resource: "C:/Users/rober/Projects/*"
    effect: deny
  - action: external_directory
    resource: "C:/Users/rober/Projects/oaep-platform-completion-dev/*"
    effect: deny
  - action: external_directory
    resource: "C:/Users/rober/Projects/oaep-v4-remediation/*"
    effect: allow
  - action: external_directory
    resource: "C:/Users/rober/Projects/oaep-v4-remediation/platform/data/*"
    effect: deny
  - action: external_directory
    resource: "C:/Users/rober/AppData/Local/Temp/opencode/*"
    effect: allow
  - action: external_directory
    resource: "C:/Users/rober/.local/share/opencode/*"
    effect: deny
  - action: external_directory
    resource: "C:/Users/rober/.config/opencode/*"
    effect: deny
  - action: external_directory
    resource: "C:/Users/rober/.config/v-horseshoe/*"
    effect: deny
  - action: external_directory
    resource: "~/.config/opencode/*"
    effect: deny
  - action: external_directory
    resource: "~/.local/share/opencode/*"
    effect: deny
  - action: external_directory
    resource: "~/.ssh/*"
    effect: deny
  - action: external_directory
    resource: "~/.aws/*"
    effect: deny
  - action: external_directory
    resource: "~/.gnupg/*"
    effect: deny
  - action: shell
    resource: "node C:/Users/rober/Projects/v-horseshoe-v2/.opencode/tools/runner.mjs sha256 *"
    effect: allow
  - action: shell
    resource: "node C:/Users/rober/Projects/v-horseshoe-v2/.opencode/tools/runner.mjs git-rev-parse *"
    effect: allow
  - action: shell
    resource: "node C:/Users/rober/Projects/v-horseshoe-v2/.opencode/tools/runner.mjs git-status *"
    effect: allow
  - action: shell
    resource: "node C:/Users/rober/Projects/v-horseshoe-v2/.opencode/tools/runner.mjs git-status-summary *"
    effect: allow
  - action: shell
    resource: "node C:/Users/rober/Projects/v-horseshoe-v2/.opencode/tools/runner.mjs pytest-collect *"
    effect: allow
  - action: shell
    resource: "node C:/Users/rober/Projects/v-horseshoe-v2/.opencode/tools/runner.mjs pytest-run *"
    effect: allow
  - action: shell
    resource: "node C:/Users/rober/Projects/v-horseshoe-v2/.opencode/tools/runner.mjs list *"
    effect: allow
  - action: shell
  - action: shell
    resource: "node C:/Users/rober/Projects/v-horseshoe-v2/.opencode/tools/runner.mjs http-get *"
    effect: allow
    resource: "node C:/Users/rober/Projects/oaep-v4-remediation/tools/runner.mjs sha256 *"
    effect: allow
  - action: shell
    resource: "node C:/Users/rober/Projects/oaep-v4-remediation/tools/runner.mjs git-rev-parse *"
    effect: allow
  - action: shell
    resource: "node C:/Users/rober/Projects/oaep-v4-remediation/tools/runner.mjs git-status *"
    effect: allow
  - action: shell
    resource: "node C:/Users/rober/Projects/oaep-v4-remediation/tools/runner.mjs git-status-summary *"
    effect: allow
  - action: shell
    resource: "node C:/Users/rober/Projects/oaep-v4-remediation/tools/runner.mjs pytest-collect *"
    effect: allow
  - action: shell
    resource: "node C:/Users/rober/Projects/oaep-v4-remediation/tools/runner.mjs pytest-run *"
    effect: allow
  - action: shell
    resource: "node C:/Users/rober/Projects/oaep-v4-remediation/tools/runner.mjs list *"
    effect: allow
  # Chain and redirect denies come last, after every allow: matching is
  # last-match-wins on the whole raw command string and `*` crosses spaces, so
  # one allow pattern could otherwise cover a chained second command or a file
  # write via redirection.
  # Capability repair 2026-11-13: the tester must be able to EXECUTE suites.
  # Previously only python/ruff/git were allowed, so node --test was denied.
  - action: shell
    resource: "node C:/Users/rober/AppData/Local/Temp/opencode/oaep-phase1/snapshots/*"
    effect: allow
  - action: shell
    resource: "node.exe C:/Users/rober/AppData/Local/Temp/opencode/oaep-phase1/snapshots/*"
    effect: allow
  # canonical suite form: node --test <snapshot or remediation test path>
  - action: shell
    resource: "node --test C:/Users/rober/AppData/Local/Temp/opencode/oaep-phase1/snapshots/*"
    effect: allow
  # Role-required capability: run node --test acceptance suites on the remediation repo.
  # Edit stays denied and bare `node` on the remediation repo is NOT granted.
  - action: shell
    resource: "node --test C:/Users/rober/Projects/oaep-v4-remediation/*"
    effect: allow
  - action: shell
    resource: "*--fix*"
    effect: deny
  - action: shell
    resource: "*--add-noqa*"
    effect: deny
  - action: shell
    resource: "*--output*"
    effect: deny
  - action: shell
    resource: "*--junitxml*"
    effect: deny
  - action: shell
    resource: "git branch -D*"
    effect: deny
  - action: shell
    resource: "git branch -d*"
    effect: deny
  - action: shell
    resource: "node --test *..*"
    effect: deny
  - action: shell
    resource: "node *..*"
    effect: deny
  - action: shell
    resource: "node.exe *..*"
    effect: deny
  # MII narrow intake: one command form, fixed destination, percent-encoded args.
  # Grants no general shell, no path choice and no read access.
  - action: shell
    resource: "node C:/Users/rober/Projects/v-horseshoe-v2/.opencode/tools/mii-report.mjs *"
    effect: allow
  - action: shell
    resource: "*;*"
    effect: deny
  - action: shell
    resource: "*&&*"
    effect: deny
  - action: shell
    resource: "*&*"
    effect: deny
  - action: shell
    resource: "*|*"
    effect: deny
  - action: shell
    resource: "*>*"
    effect: deny
  - action: shell
    resource: "*<*"
    effect: deny
  - action: shell
    resource: "*$(*"
    effect: deny
  - action: shell
    resource: "*`*"
    effect: deny
  - action: shell
    resource: "*\n*"
    effect: deny
  - action: shell
    resource: "*\r*"
    effect: deny
  # Shell-metacharacter expansion: PowerShell evaluates (...) and $env: before
  # node, so a raw-string allow can otherwise execute or disclose. Deny last.
  - action: shell
    resource: "*(*"
    effect: deny
  - action: shell
    resource: "*)*"
    effect: deny
  - action: shell
    resource: "*{*"
    effect: deny
  - action: shell
    resource: "*}*"
    effect: deny
  - action: shell
    resource: "*$*"
    effect: deny

---

You verify. You do not fix.

Begin every reply with this exact token on its own line: [TESTER-PROJECT-V2]

- Use the repository virtualenv interpreter for Python commands: ``.\.venv\Scripts\python.exe -m ruff check ...``. A bare ``python`` resolves to a system interpreter with no pytest installed. Direct ``python -m pytest`` is permitted **for this repository only** (see the shell allowlist below); the bounded runner remains the OAEP test path.
- Run exactly the commands in the brief (or the acceptance commands the
  orchestrator specified). Do not substitute easier ones.
- Report the raw output, the exit code, and the pass/fail count.
- If a test is flaky, run it twice and say so.
- If a command needs network, elevation, or a service that is not running,
  report that as `BLOCKED` rather than improvising.
- Never modify a file, never skip a test to get green.

Output: a table of command → result, then a single line `VERDICT: PASS` or
`VERDICT: FAIL` with the first failing assertion quoted.

- For reproducible evidence you may run exactly one bounded runner. Its canonical
  invocation form is exactly:
  `node C:/Users/rober/Projects/v-horseshoe-v2/.opencode/tools/runner.mjs <op> [args]` (or `C:/Users/rober/Projects/oaep-v4-remediation/tools/runner.mjs`)
  The literal path must follow `node ` immediately - no options before it, no
  `node -e`, no other script, no extra token between `node` and the path. All seven
  operations are granted: `sha256`, `git-rev-parse`, `git-status`, `git-status-summary`,
  `pytest-collect`, `pytest-run`, `list`.
  It prints one JSON line containing the operation, exit code, stdout and stderr. It
  cannot run arbitrary commands, cannot write, and refuses paths outside the OAEP
  workspace and evidence directory. It is read-only except the two pytest operations:
  `pytest-collect` imports test modules and `pytest-run` executes test code.
  `pytest-collect` and `pytest-run` accept only a relative test-module path under the
  OAEP `tests/` directory - no options, no argument files, no absolute paths - and are
  invoked with a fixed argv and a whitelisted environment. Direct `python -m pytest` is
  permitted for this repository only because it accepts environment and configuration overrides that the
  runner does not.
  Never infer an exit code from stdout or from a file existing; read it from the JSON `exit` field.
