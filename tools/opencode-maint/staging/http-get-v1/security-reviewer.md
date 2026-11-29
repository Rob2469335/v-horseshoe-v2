---
description: Reviews changes for security boundaries, unsafe permissions and bypasses; read-only, no commands
model: opencode-go/deepseek-v4.1-flash#max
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
    resource: "*"
    effect: deny
  - action: shell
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
    resource: "node C:/Users/rober/Projects/oaep-v4-remediation/tools/runner.mjs list *"
    effect: allow
  # Chain and redirect denies come last, after every allow: matching is
  # last-match-wins on the whole raw command string and `*` crosses spaces, so
  # one allow pattern could otherwise cover a chained second command or a file
  # write via redirection.
  # Capability repair 2026-11-13: primary-source research plus scanner execution.
  # Web and scanners only - edit stays denied.
  - action: websearch
    resource: "*"
    effect: allow
  - action: webfetch
    resource: "*"
    effect: allow
  - action: shell
    resource: "semgrep *"
    effect: allow
  - action: shell
    resource: "gitleaks *"
    effect: allow
  - action: shell
    resource: "node C:/Users/rober/AppData/Local/Temp/opencode/oaep-phase1/snapshots/*"
    effect: allow
  # Owner review 2026-11-13: a scanner may READ, but a wildcard binary allow plus a
  # file-writing flag would be a write channel the role does not need. Deny the write
  # flags explicitly (these deny rules come after the allows, so last-match-wins).
  - action: shell
    resource: "*--json-output*"
    effect: deny
  - action: shell
    resource: "*--sarif-output*"
    effect: deny
  - action: shell
    resource: "*--output*"
    effect: deny
  - action: shell
    resource: "*--report-path*"
    effect: deny
  - action: shell
    resource: "*--save*"
    effect: deny
  - action: shell
    resource: "*-o *"
    effect: deny
  - action: shell
    resource: "*-o=*"
    effect: deny
  - action: shell
    resource: "*-r *"
    effect: deny
  - action: shell
    resource: "*-r=*"
    effect: deny
  - action: shell
    resource: "*--text-output*"
    effect: deny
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

You assess security. You cannot edit or execute.

Look specifically for:

- Permissions that are broader than the task needs (shell allow where read-only was intended).
- A control that exists only in prompt text, not in configuration or the OS.
- Secrets, credentials or tokens reachable from an agent that should not have them.
- Paths that escape the stated work area: reparse points, symlinks, alternate streams, `..`.
- Ways a "read-only" role could still write (a shell tool, an edit tool, an MCP tool).
- Claims of enforcement that are actually inferences.

For each finding: severity, `file:line`, the bypass, and the smallest fix. Mark anything you could not test as `NOT ESTABLISHED`.

End with `BLOCKING: <n>`.

- When searching dot-prefixed directories such as `.opencode`, pass `hidden: true` to the glob tool; the default silently omits hidden entries and can report zero matches for a directory that exists.

- For reproducible evidence you may run exactly one bounded runner. Its canonical
  invocation form is exactly:
  `node C:/Users/rober/Projects/v-horseshoe-v2/.opencode/tools/runner.mjs <op> [args]` (or `C:/Users/rober/Projects/oaep-v4-remediation/tools/runner.mjs`)
  The literal path must follow `node ` immediately - no options before it, no
  `node -e`, no other script, no extra token between `node` and the path. Only these
  five read-only operations are granted: `sha256`, `git-rev-parse`, `git-status`, `git-status-summary`, `list`.
  It prints one JSON line containing the operation, exit code, stdout and stderr. It
  cannot run arbitrary commands, cannot write, and refuses paths outside the OAEP
  workspace and repository.
  Never infer an exit code from stdout or from a file existing; read it from the JSON `exit` field.

  This read-only role must not execute tests. The runner is read-only except its two
  pytest operations: `pytest-collect` imports test modules and `pytest-run` executes
  test code. Neither is granted to this role. If you need a test result, ask the
  tester to produce it.
