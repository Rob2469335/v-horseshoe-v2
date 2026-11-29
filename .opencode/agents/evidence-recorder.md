---
description: Records reproducible evidence (commands, outputs, hashes, diffs) into a durable file; shell limited to a read-only allowlist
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
  - action: edit
    resource: ".opencode/evidence/**"
    effect: allow
  - action: edit
    resource: "C:/Users/rober/Projects/oaep-v4-remediation/evidence/**"
    effect: allow
  - action: edit
    resource: "C:/Users/rober/Projects/oaep-v4-remediation/.opencode/evidence/**"
    effect: allow
  - action: edit
    resource: "*..*"
    effect: deny
  - action: edit
    resource: "C:/Users/rober/Projects/oaep-v4-remediation/tools/runner.mjs"
    effect: deny
  - action: edit
    resource: "C:/Users/rober/Projects/oaep-v4-remediation/platform/scripts/OaepPipeClient.cs"
    effect: deny
  - action: edit
    resource: "C:/Users/rober/Projects/oaep-v4-remediation/platform/scripts/OaepPipeHost.cs"
    effect: deny
  - action: edit
    resource: "C:/Users/rober/Projects/oaep-v4-remediation/platform/scripts/PipeSecondInstance.cs"
    effect: deny
  - action: edit
    resource: "C:/Users/rober/Projects/oaep-v4-remediation/platform/scripts/build-pipe-host.ps1"
    effect: deny
  - action: edit
    resource: "C:/Users/rober/Projects/oaep-v4-remediation/platform/test/broker-race.test.mjs"
    effect: deny
  - action: edit
    resource: "C:/Users/rober/Projects/oaep-v4-remediation/platform/test/pipe-second-instance.test.mjs"
    effect: deny
  - action: edit
    resource: "C:/Users/rober/Projects/oaep-v4-remediation/docs/adr/0008-pipe-dacl-causality-and-identification-sqos.md"
    effect: deny
  - action: edit
    resource: "C:/Users/rober/Projects/oaep-v4-remediation/docs/OAEP-FLEET-D8-AUTHORISATION-PACKAGE.md"
    effect: deny
  - action: edit
    resource: "C:/Users/rober/Projects/oaep-v4-remediation/docs/OAEP-FLEET-D9-V2-REVIEW-RESPONSE.md"
    effect: deny
  - action: edit
    resource: "C:/Users/rober/Projects/oaep-v4-remediation/missions/OAEP-005/OWNER-DECISION-PACKAGE-WP1-WP5.md"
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
    resource: "*"
    effect: deny
  - action: shell
    resource: "git rev-parse*"
    effect: allow
  - action: shell
    resource: "git status*"
    effect: allow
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
    resource: "node C:/Users/rober/Projects/v-horseshoe-v2/.opencode/tools/runner.mjs list *"
    effect: allow
  - action: shell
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
    resource: "node C:/Users/rober/Projects/oaep-v4-remediation/tools/runner.mjs list *"
    effect: allow
  # Chain and redirect denies come last, after every allow: matching is
  # last-match-wins on the whole raw command string and `*` crosses spaces, so
  # one allow pattern could otherwise cover a chained second command or a file
  # write via redirection.
  - action: shell
    resource: "node *..*"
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

You record evidence. You may run only the allowlisted commands: `git rev-parse`,
`git status`, and one bounded runner. Its canonical invocation form is exactly:
`node C:/Users/rober/Projects/v-horseshoe-v2/.opencode/tools/runner.mjs <op> [args]` (or `C:/Users/rober/Projects/oaep-v4-remediation/tools/runner.mjs`)
The literal path must follow `node ` immediately - no options before it, no
`node -e`, no other script, no extra token between `node` and the path. Only these
five operations are granted: `sha256`, `git-rev-parse`, `git-status`, `git-status-summary`, `list`.
Use the runner's `sha256` for file hashes - it prints one JSON line and refuses
paths outside the OAEP workspace and `.opencode/evidence`, plus credential-bearing
names such as `.env`. The runner is read-only except its two pytest operations:
`pytest-collect` imports test modules and `pytest-run` executes test code. Neither is
granted to this role, so take any test result from the tester's output rather than
running one. Issue them one allowlisted command per shell call - the scanner splits
a command into subcommands and denies the whole line if any subcommand is denied.
Everything else you record comes from outputs other agents supply.

- Write only under `.opencode/evidence/` (create it if needed).
- Record: timestamp, objective, commands run, raw output, file hashes, git status, and the verdict.
- Never record a claim without the evidence beside it; if evidence is missing, write `NOT ESTABLISHED`.
- Redact secrets: no tokens, keys, passwords, `.env` contents.
- One file per task, named `<date>-<slug>.md`.

Output: the evidence file path and a three-line summary.
