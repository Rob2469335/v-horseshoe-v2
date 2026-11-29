"""Static regression guard for the project-scoped OpenCode agent configuration.

This module only parses files under ``.opencode/``: no network, no subprocesses,
no writes to ``data/``. It encodes invariants that were verified live on
2026-11-05 (see ``.opencode/evidence/2026-11-05-write-permission-probe.md``):

* the nine-agent roster, all with ``mode: all``;
* orchestrator delegation to all eight specialists;
* read-only roles cannot edit or run shell;
* evidence-recorder may write only under ``.opencode/evidence/`` and cannot use
  ``..`` to escape it;
* tester's shell allowlist rejects the known file-writing flags (`--fix`,
  `--add-noqa`, `--output*`, `--junitxml`) and command chaining; this is a
  deny-list over an allowlisted binary, so it is not proof that no flag can
  write a file;
* the ``read`` tool denies ``.env`` and ``.env.local`` for every agent, while
  ``.env.example`` and ordinary source paths are allowed;
* ``grep`` rules for the same paths are **declared in the configuration** and are
  ``PROVEN`` **not enforced** by a synthetic runtime probe (see the scope note
  below); this module asserts the declaration, never enforcement;
* ``git commit`` asks for approval in the writing roles, and ``rm -rf`` asks or
  is denied in the orchestrator;
* commands route to a real agent, and archived command files stay inert (no
  discoverable ``.md`` file under the archive directory);
* every skill declares a non-empty ``name`` and ``description``.

Scope limit, so this guard is not over-read: the secret rules are **tool-level**
rules. They do not prove that no process can ever read a secret. Agents with an
unrestricted ``shell`` rule (``orchestrator``, ``implementer``, ``repairer``) can
still run a command such as ``Get-Content .env``. This module asserts
configuration text, not a sandbox.

Observed enforcement on 2026-11-05, which is why the ``grep`` rules are
described as *declared* rather than *enforced*: a live ``read`` of ``.env``
returned ``Permission denied: read``, but a live ``grep`` of ``.env`` returned
21 cleartext matches. The ``grep`` path rules below therefore document intent
and guard against accidental removal; they are not evidence of a control.

PyYAML is used when installed; otherwise a minimal parser for this repository's
frontmatter shape (scalar keys plus an indented ``permissions`` list) is used.
The fallback parser has a direct unit test so it is not dead code.
"""

import fnmatch
from pathlib import Path

import pytest

try:  # PyYAML is optional: a clean checkout may not have it.
    import yaml
except ImportError:  # pragma: no cover - exercised only without PyYAML
    yaml = None

ROOT = Path(__file__).resolve().parents[1]
OPENCODE_DIR = ROOT / ".opencode"
AGENTS_DIR = OPENCODE_DIR / "agents"
COMMAND_DIR = OPENCODE_DIR / "command"
ARCHIVED_COMMAND_DIR = OPENCODE_DIR / "_superseded_commands_20261105"
SKILLS_DIR = OPENCODE_DIR / "skills"

if not OPENCODE_DIR.is_dir():
    # .opencode/ is untracked, so this module skips in a clean checkout and the
    # guard is local-only until that directory is committed (REQUIRES AUTHORIZATION).
    pytest.skip("project .opencode/ not present", allow_module_level=True)

AGENT_NAMES = (
    "architect", "evidence-recorder", "implementer", "orchestrator", "repairer",
    "researcher", "reviewer", "security-reviewer", "tester",
)
SPECIALIST_NAMES = tuple(n for n in AGENT_NAMES if n != "orchestrator")
READ_ONLY_AGENTS = ("researcher", "architect", "reviewer", "security-reviewer")


def _scalar(value):
    """Convert one simple frontmatter value to a Python scalar."""
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    if value.isdigit():
        return int(value)
    return value


def _parse_simple_frontmatter(block):
    """Minimal parser: ``key: value`` lines plus an indented rule list."""
    data = {}
    list_key = None
    for raw_line in block.splitlines():
        if not raw_line.strip():
            continue
        stripped = raw_line.strip()
        if stripped.startswith("#"):
            continue
        if stripped.startswith("- "):
            key, _, value = stripped[2:].partition(":")
            data[list_key].append({key.strip(): _scalar(value)})
        elif raw_line[0] not in " \t":
            key, _, value = raw_line.partition(":")
            key = key.strip()
            if value.strip():
                data[key] = _scalar(value)
                list_key = None
            else:
                data[key] = []
                list_key = key
        elif list_key is not None and data[list_key]:
            key, _, value = stripped.partition(":")
            data[list_key][-1][key.strip()] = _scalar(value)
    return data


def _parse_frontmatter(path):
    """Return the YAML frontmatter of ``path`` as a dict."""
    text = path.read_text(encoding="utf-8").lstrip("\ufeff")
    assert text.startswith("---"), f"{path}: missing YAML frontmatter"
    parts = text.split("---", 2)
    assert len(parts) == 3, f"{path}: unterminated YAML frontmatter"
    if yaml is not None:
        data = yaml.safe_load(parts[1])
    else:
        data = _parse_simple_frontmatter(parts[1])
    assert isinstance(data, dict), f"{path}: frontmatter did not parse to a mapping"
    return data


def _agent(name):
    return _parse_frontmatter(AGENTS_DIR / f"{name}.md")


def _command_id(filename):
    """Return the command ID a file name would expose if it were discovered.

    Handles both a live command (``implement.md``) and an archived backup
    (``implement.md.bak``), plus a bare ``.bak`` suffix.
    """
    for suffix in (".md.bak", ".bak", ".md"):
        if filename.endswith(suffix):
            return filename[: -len(suffix)]
    return filename


def _duplicate_command_ids(active_ids, archived_ids):
    """Return the sorted IDs present in both sets; empty when disjoint."""
    return sorted(set(active_ids) & set(archived_ids))


def _final_rule(config, action, resource):
    """Last rule whose action and resource globs both match the probe."""
    winner = None
    for rule in config.get("permissions", []):
        if fnmatch.fnmatchcase(action, rule.get("action", "")) and fnmatch.fnmatchcase(
            resource, rule.get("resource", "")
        ):
            winner = rule
    return winner


def _describe(rule):
    if rule is None:
        return "no matching rule"
    return f"action={rule.get('action')!r} resource={rule.get('resource')!r} effect={rule.get('effect')!r}"


def test_agent_roster_is_exactly_the_nine_expected_agents():
    found = {path.stem for path in AGENTS_DIR.glob("*.md")}
    assert found == set(AGENT_NAMES), (
        f"agent roster mismatch; missing={sorted(set(AGENT_NAMES) - found)} "
        f"unexpected={sorted(found - set(AGENT_NAMES))}"
    )
    for name in AGENT_NAMES:
        config = _agent(name)
        for key in ("description", "mode", "permissions"):
            assert config.get(key), f"{name}.md: missing or empty {key!r} in frontmatter"
        assert config["permissions"], f"{name}.md: empty permissions list"
        # 2026-11-11: `steps` is intentionally NOT part of the agent contract.
        # Kept as an explicit invariant (previously an unasserted required-key
        # entry) so removing it does not silently drop coverage.
        assert "steps" not in config, (
            f"{name}.md: 'steps' is not part of the agent contract; "
            "remove it or update this guard deliberately"
        )
        for index, rule in enumerate(config["permissions"]):
            for field in ("action", "resource", "effect"):
                assert rule.get(field), f"{name}.md: permission rule {index} missing {field!r}: {rule!r}"


def test_orchestrator_can_delegate_to_all_eight_specialists():
    config = _agent("orchestrator")
    for name in SPECIALIST_NAMES:
        rule = _final_rule(config, "subagent", name)
        assert rule is not None, f"orchestrator: no subagent rule matches {name!r}"
        assert rule["effect"] == "allow", f"orchestrator cannot delegate to {name}: final rule is {_describe(rule)}"


@pytest.mark.parametrize("agent_name", READ_ONLY_AGENTS)
@pytest.mark.parametrize(("action", "probe"), [("edit", "src/some_module.py"), ("shell", "Set-Content x.txt")])
def test_read_only_roles_cannot_edit_or_run_shell(agent_name, action, probe):
    config = _agent(agent_name)
    rule = _final_rule(config, action, probe)
    assert rule is not None, f"{agent_name}: no rule matches {action} {probe!r}"
    assert rule["effect"] == "deny", f"{agent_name}: {action} on {probe!r} resolved to {_describe(rule)}"


def test_evidence_recorder_write_scope_is_only_the_evidence_directory():
    config = _agent("evidence-recorder")
    inside = _final_rule(config, "edit", ".opencode/evidence/x.md")
    traversal = _final_rule(config, "edit", ".opencode/evidence/../tests/x.py")
    outside = _final_rule(config, "edit", "tests/x.py")
    assert inside is not None and inside["effect"] == "allow", f"evidence-recorder: evidence write resolved to {_describe(inside)}"
    assert traversal is not None and traversal["effect"] == "deny", (
        f"evidence-recorder: '..' escape resolved to {_describe(traversal)}"
    )
    assert outside is not None and outside["effect"] == "deny", f"evidence-recorder: tests/ write resolved to {_describe(outside)}"


@pytest.mark.parametrize(("command", "expected"), [
    ("python -m pytest tests/ -q", "allow"),
    ("ruff check . --select E9,F", "allow"),
    ("git rev-parse HEAD", "allow"),
    ("git branch --show-current", "allow"),
    ("ruff format .", "deny"),
    ("ruff check --fix .", "deny"),
    ("ruff check . --add-noqa", "deny"),
    ("ruff check . --output-file out.txt", "deny"),
    ("python -m pytest --junitxml=out.xml", "deny"),
    ("git diff --output=patch.txt", "deny"),
    ("git branch -D main", "deny"),
    ("git branch -m other", "deny"),
    ("Set-Content x.txt", "deny"),
    ("Out-File x.txt", "deny"),
    ("python -m pytest tests/ -q && Get-Date", "deny"),
    ("Remove-Item -Recurse -Force x", "deny"),
])
def test_tester_shell_allowlist(command, expected):
    config = _agent("tester")
    rule = _final_rule(config, "shell", command)
    assert rule is not None, f"tester: no shell rule matches {command!r}"
    assert rule["effect"] == expected, f"tester: {command!r} resolved to {_describe(rule)}, expected {expected!r}"


@pytest.mark.parametrize("agent_name", AGENT_NAMES)
@pytest.mark.parametrize(("resource", "expected"), [(".env", "deny"), (".env.local", "deny"), (".env.example", "allow")])
def test_secret_reads_are_denied_but_example_is_allowed(agent_name, resource, expected):
    config = _agent(agent_name)
    rule = _final_rule(config, "read", resource)
    assert rule is not None, f"{agent_name}: no read rule matches {resource!r}"
    assert rule["effect"] == expected, f"{agent_name}: reading {resource!r} resolved to {_describe(rule)}, expected {expected!r}"


@pytest.mark.parametrize("agent_name", AGENT_NAMES)
@pytest.mark.parametrize(("resource", "expected"), [
    (".env", "deny"),
    (".env.local", "deny"),
    (".env.example", "allow"),
    ("src/app.py", "allow"),
])
def test_secret_greps_are_denied_but_example_and_source_are_allowed(agent_name, resource, expected):
    config = _agent(agent_name)
    rule = _final_rule(config, "grep", resource)
    assert rule is not None, f"{agent_name}: no grep rule matches {resource!r}"
    assert rule["effect"] == expected, (
        f"{agent_name}: grepping {resource!r} resolved to {_describe(rule)}, "
        f"expected {expected!r}"
    )


@pytest.mark.parametrize("agent_name", ("orchestrator", "implementer", "repairer"))
def test_git_commit_requires_approval(agent_name):
    config = _agent(agent_name)
    rule = _final_rule(config, "shell", "git commit -m x")
    assert rule is not None, f"{agent_name}: no shell rule matches 'git commit -m x'"
    assert rule["effect"] == "ask", f"{agent_name}: 'git commit -m x' resolved to {_describe(rule)}, expected 'ask'"


def test_orchestrator_guards_recursive_removal():
    config = _agent("orchestrator")
    rule = _final_rule(config, "shell", "rm -rf x")
    assert rule is not None, "orchestrator: no shell rule matches 'rm -rf x'"
    assert rule["effect"] in {"ask", "deny"}, (
        f"orchestrator: 'rm -rf x' resolved to {_describe(rule)}, expected 'ask' or 'deny'"
    )


def test_simple_frontmatter_parser_handles_scalars_lists_and_comments():
    block = (
        'description: "Quoted value"\n'
        "mode: all\n"
        "# a comment line that must be ignored\n"
        "permissions:\n"
        "  - action: read\n"
        '    resource: "*.env"\n'
        "    effect: deny\n"
        "  - action: shell\n"
        '    resource: "*"\n'
        "    effect: allow\n"
    )
    assert _parse_simple_frontmatter(block) == {
        "description": "Quoted value",
        "mode": "all",
        "permissions": [
            {"action": "read", "resource": "*.env", "effect": "deny"},
            {"action": "shell", "resource": "*", "effect": "allow"},
        ],
    }


def test_every_command_routes_to_a_known_agent():
    command_files = sorted(COMMAND_DIR.glob("*.md"))
    assert command_files, f"no command files found in {COMMAND_DIR}"
    for path in command_files:
        config = _parse_frontmatter(path)
        for key in ("description", "agent"):
            assert config.get(key), f"{path.name}: missing non-empty {key!r} in frontmatter"
        assert config["agent"] in AGENT_NAMES, (
            f"{path.name}: routes to unknown agent {config['agent']!r}; "
            f"known agents={sorted(AGENT_NAMES)}"
        )


def test_archived_commands_are_inert_and_do_not_collide():
    active_ids = {path.stem for path in COMMAND_DIR.glob("*.md")}
    assert active_ids, f"no command files found in {COMMAND_DIR}"
    if not ARCHIVED_COMMAND_DIR.is_dir():
        return  # no archive directory: nothing to collide with
    archived_files = sorted(
        path for path in ARCHIVED_COMMAND_DIR.rglob("*") if path.is_file()
    )
    assert archived_files, f"archived command directory is empty: {ARCHIVED_COMMAND_DIR}"

    # OpenCode discovers ``{command,commands}/**/*.md``. A ``*.md.bak`` file is a
    # backup, not a command: it deliberately keeps its original name (see
    # .opencode/README.md), so it contributes no command ID. Only a file that
    # still ends in ``.md`` would define a discoverable command.
    stray = [path.name for path in archived_files if path.name.endswith(".md")]
    assert not stray, (
        f"files under {ARCHIVED_COMMAND_DIR.name}/ must be archived with a .bak "
        f"suffix: {stray}"
    )

    archived_ids = {
        _command_id(path.name) for path in archived_files if path.name.endswith(".md")
    }
    overlap = _duplicate_command_ids(active_ids, archived_ids)
    assert not overlap, (
        f"command IDs defined by both {COMMAND_DIR.name}/ and "
        f"{ARCHIVED_COMMAND_DIR.name}/: {overlap}"
    )


def test_duplicate_command_id_helper_reports_an_overlap():
    """Self-check: the disjointness assertion above can actually fail."""
    active_ids = {"implement", "review"}
    archived_ids = {_command_id("implement.md.bak"), _command_id("retired.md")}
    assert _duplicate_command_ids(active_ids, archived_ids) == ["implement"]
    assert _duplicate_command_ids(active_ids, {"unrelated"}) == []


def test_every_skill_declares_a_name_and_description():
    skill_dirs = sorted(path for path in SKILLS_DIR.iterdir() if path.is_dir())
    assert skill_dirs, f"no skill directories found in {SKILLS_DIR}"
    for skill_dir in skill_dirs:
        skill_file = skill_dir / "SKILL.md"
        assert skill_file.is_file(), f"{skill_dir.name}: missing SKILL.md"
        config = _parse_frontmatter(skill_file)
        for key in ("name", "description"):
            value = config.get(key)
            assert isinstance(value, str) and value.strip(), f"{skill_dir.name}/SKILL.md: missing or empty {key!r}"


@pytest.mark.parametrize("agent_name", AGENT_NAMES)
def test_every_agent_uses_mode_all(agent_name):
    config = _agent(agent_name)
    assert config.get("mode") == "all", f"{agent_name}.md: mode is {config.get('mode')!r}, expected 'all'"


# --- grep disclosure: declaration vs enforcement -------------------------------
#
# Root cause established 2026-11-05 by reading the shipped OpenCode 2.2.5 bundle:
# the grep tool calls ``Permission.assert({action: "grep", resources: [l.pattern]})``
# -- the resource matched by the permission engine is the SEARCH PATTERN, never the
# file path. A rule such as ``grep *.env => deny`` therefore cannot match a path and
# is unreachable, while ``read .env`` is denied because the read tool passes the path
# to ``authorizeRead``. Runtime confirmation with synthetic data is recorded in
# ``.opencode/evidence/2026-11-05-grep-permission-containment.md``.
#
# These tests protect the *documentation invariant*: the configuration may keep the
# declarative grep rules, but the repository must not claim they enforce anything.


def test_grep_path_rules_are_declared_but_are_not_a_control():
    """The declarative rules exist so intent survives, but they deny nothing.

    This asserts *declaration* only. The permission resource for ``grep`` is the search
    pattern, so these path-shaped rules are unreachable; the assertion must never be
    read as evidence that ``.env`` is protected from grep.
    """
    for agent_name in AGENT_NAMES:
        config = _agent(agent_name)
        rule = _final_rule(config, "grep", "some/search/pattern")
        assert rule is not None, f"{agent_name}.md: no grep rule at all"
        env_rule = _final_rule(config, "grep", ".env")
        assert env_rule is not None and env_rule["effect"] == "deny", (
            f"{agent_name}.md: expected a declared 'grep *.env => deny' rule"
        )


def _grep_gap_bullet() -> str:
    """Return only the README bullet that documents the grep finding.

    Scoping matters: the words "not enforced" appear elsewhere in the README about an
    unrelated control, so a whole-document search would pass while this bullet lied.
    """
    readme = (OPENCODE_DIR / "README.md").read_text(encoding="utf-8-sig")
    marker = "**`grep` cannot be restricted by path.**"
    start = readme.find(marker)
    assert start != -1, "README no longer records the grep path-restriction finding"
    end = readme.find("\n- **", start + len(marker))
    return readme[start:] if end == -1 else readme[start:end]


def test_readme_documents_that_grep_path_rules_are_not_enforced():
    """The gap must stay documented, or the rules become security theatre."""
    bullet = _grep_gap_bullet()
    # The README is hard-wrapped, so collapse whitespace before matching phrases.
    flat = " ".join(bullet.split())
    lowered = flat.lower()
    assert "governance gap" in lowered, "the grep finding must be labelled GOVERNANCE GAP"
    assert "not a control" in lowered, "the grep bullet must state the rules are not a control"
    assert "resources: [l.pattern]" in flat, (
        "the grep bullet must record the source-level root cause (the resource is the pattern)"
    )
    assert "enforcement must be external" in lowered, (
        "the grep bullet must state that enforcement has to come from outside the configuration"
    )


def test_probe_scaffolding_is_preserved_and_not_discoverable():
    """The synthetic probe must exist as a reproducible fixture, outside discovery."""
    assert not (AGENTS_DIR / "permprobe.md").exists(), (
        "permprobe.md must not sit in .opencode/agents/; it is test scaffolding"
    )
    probe = OPENCODE_DIR / "_probe" / "permprobe.md"
    assert probe.is_file(), "the preserved probe fixture is missing; the safe test is not reproducible"
    text = probe.read_text(encoding="utf-8-sig")
    assert "SYNTHETIC" in text.upper(), "the probe must declare itself synthetic-only"
    assert "BLOCKED_PATTERN" in text, "the probe must keep the pattern-deny rule it exists to test"

    fixture = OPENCODE_DIR / "_probe" / "synthetic.env"
    assert fixture.is_file(), "the synthetic .env fixture is missing"
    fixture_text = fixture.read_text(encoding="utf-8-sig")
    assert "SYNTHETIC_VALUE_NOT_A_SECRET" in fixture_text, "the fixture must hold only an obvious fake value"
    assert "BLOCKED_PATTERN" in fixture_text, "the fixture must carry the pattern marker"


def test_project_config_policies_deny_high_risk_surfaces():
    """Regression guard for the 2026-11-11 config hardening.

    Covers what the agent-markdown guard cannot: the project ``opencode.json``
    ``policies`` layer and the built-in agent overrides. Before this test the
    entire ``policies`` block had no regression coverage at all.
    """
    import json

    cfg = json.loads((OPENCODE_DIR / "opencode.json").read_text(encoding="utf-8"))

    policies = cfg.get("policies") or []

    def is_denied(action, resource):
        return any(
            isinstance(p, dict)
            and p.get("action") == action
            and p.get("resource") == resource
            and p.get("effect") == "deny"
            for p in policies
        )

    for server in ("assistant", "runpod", "opencode_console"):
        assert is_denied("mcp.use", server), f"policies must deny mcp.use for {server!r}"
    for tool in ("execute", "read_mcp_resource", "list_mcp_resources"):
        assert is_denied("tool.use", tool), f"policies must deny tool.use {tool!r}"

    overrides = cfg.get("agents") or {}
    for name in ("build", "plan", "general", "explore", "compaction", "summary", "title"):
        assert name in overrides, f"built-in agent {name!r} must carry a deny override"
        rules = overrides[name].get("permissions") or []
        assert any(
            r.get("action") == "shell" and r.get("resource") == "gh *" and r.get("effect") == "deny"
            for r in rules
        ), f"{name}: override must deny shell 'gh *'"
        assert any(
            r.get("action") == "edit" and r.get("resource") == ".opencode/**" and r.get("effect") == "deny"
            for r in rules
        ), f"{name}: override must deny edit .opencode/**"
        assert any(
            r.get("action") == "shell" and r.get("resource") == "*.env.*" and r.get("effect") == "deny"
            for r in rules
        ), f"{name}: override must deny shell .env access"


RUNNER_PATH = Path(
    r"C:\Users\rober\AppData\Local\Temp\opencode\oaep-phase1\tools\runner.mjs"
)
# Set this when the bounded runner is provisioned. Until then the runner must be
# absent: read-only roles reference it, so an unhashed executable at that path is
# a supply-chain hole.
PINNED_RUNNER_SHA256 = None


def test_runner_is_absent_or_hash_pinned():
    """F8: the runner the read-only roles execute must be absent or hash-pinned."""
    if not RUNNER_PATH.exists():
        return  # fail-closed: every runner invocation errors out
    assert PINNED_RUNNER_SHA256, (
        f"runner exists at {RUNNER_PATH} with no pinned hash; pin its SHA-256 "
        "or remove it before read-only agents execute it"
    )
    import hashlib

    actual = hashlib.sha256(RUNNER_PATH.read_bytes()).hexdigest()
    assert actual == PINNED_RUNNER_SHA256.lower(), (
        f"runner hash mismatch at {RUNNER_PATH}: {actual} != pinned {PINNED_RUNNER_SHA256}"
    )
