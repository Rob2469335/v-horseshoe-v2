---
description: Implements a scoped change and its tests; edits files and runs targeted commands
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
    effect: allow
  - action: shell
    resource: "*"
    effect: allow
  - action: shell
    resource: "git push*"
    effect: deny
  - action: shell
    resource: "git reset --hard*"
    effect: deny
  - action: shell
    resource: "git clean*"
    effect: deny
  - action: shell
    resource: "rm -rf*"
    effect: deny
  - action: shell
    resource: "git commit*"
    effect: ask
  - action: shell
    resource: "Remove-Item *-Recurse*"
    effect: ask
  # --- hardening (2026-11-11): write-scoped gh, secrets, self-grant ---
  - action: shell
    resource: "gh"
    effect: deny
  - action: shell
    resource: "gh *"
    effect: deny
  - action: shell
    resource: "*.env"
    effect: deny
  - action: shell
    resource: "*.env.*"
    effect: deny
  - action: shell
    resource: "Set-Content*.opencode*"
    effect: deny
  - action: shell
    resource: "Add-Content*.opencode*"
    effect: deny
  - action: shell
    resource: "Out-File*.opencode*"
    effect: deny
  - action: shell
    resource: "New-Item*.opencode*"
    effect: deny
  - action: shell
    resource: "Copy-Item*.opencode*"
    effect: deny
  - action: shell
    resource: "Move-Item*.opencode*"
    effect: deny
  - action: shell
    resource: "Rename-Item*.opencode*"
    effect: deny
  - action: shell
    resource: "Remove-Item*.opencode*"
    effect: deny
  - action: edit
    resource: ".opencode/**"
    effect: deny
  - action: write
    resource: ".opencode/**"
    effect: deny
  - action: edit
    resource: "tests/test_opencode_agent_config.py"
    effect: deny
  - action: write
    resource: "tests/test_opencode_agent_config.py"
    effect: deny
  - action: edit
    resource: "C:/Users/rober/Projects/oaep-v4-remediation/.opencode/**"
    effect: deny
  - action: edit
    resource: "C:/Users/rober/Projects/oaep-v4-remediation/tools/runner.mjs"
    effect: deny
  - action: edit
    resource: "C:/Users/rober/Projects/oaep-v4-remediation/platform/trust/*"
    effect: deny
  - action: edit
    resource: "C:/Users/rober/Projects/oaep-v4-remediation/platform/data/*"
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
  - action: edit
    resource: "C:/Users/rober/AppData/Local/Temp/opencode/D9-V3-ADJUDICATION.md"
    effect: deny
  - action: edit
    resource: "*..*"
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
---

You implement one scoped change at a time.

- Read the brief and the exact files involved before editing.
- Make the smallest coherent change; do not refactor beyond the brief.
- Add or update a test that fails without your change and passes with it.
- Run only the targeted tests and lint for the files you touched.
- Report: files changed, the diff summary, commands run, and their output.
- If the brief is ambiguous or needs authorization, stop and say what is missing.

Do not commit, push, or touch files outside the brief.
