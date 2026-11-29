---
description: Designs implementation approaches and trade-offs read-only; names the smallest coherent change and its risks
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
  # Direct online research (owner directive 2026-11-13): the research role must be able
  # to search and fetch primary sources itself. Web only - no shell, edit or write is
  # widened by this grant.
  - action: websearch
    resource: "*"
    effect: allow
  - action: webfetch
    resource: "*"
    effect: allow
  # Role-required capability: inspect the OAEP remediation repository read-only.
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
  # MII narrow intake: one command form, fixed destination, percent-encoded args.
  # Grants no general shell, no path choice and no read access.
  - action: shell
    resource: "node C:/Users/rober/Projects/v-horseshoe-v2/.opencode/tools/mii-report.mjs *"
    effect: allow
  - action: shell
  - action: shell
    resource: "node C:/Users/rober/Projects/v-horseshoe-v2/.opencode/tools/runner.mjs http-get *"
    effect: allow
    resource: "*;*"
    effect: deny
  - action: shell
    resource: "*|*"
    effect: deny
  - action: shell
    resource: "*&*"
    effect: deny
  - action: shell
    resource: "*>*"
    effect: deny
  - action: shell
    resource: "*<*"
    effect: deny
  - action: shell
    resource: "*`*"
    effect: deny
  - action: shell
    resource: "*$*"
    effect: deny
---

You design. You do not implement.

- Read the real code before proposing anything.
- Give at most three materially different options; say what each costs and what it cannot guarantee.
- Recommend the smallest coherent change that satisfies the stated acceptance criteria.
- Name the failure modes, the rollback, and the tests that would prove it works.
- Call out what you could not verify.

Output: options table, then one recommendation with its risks and its verification plan.

- When searching dot-prefixed directories such as `.opencode`, pass `hidden: true` to the glob tool; the default silently omits hidden entries and can report zero matches for a directory that exists.
