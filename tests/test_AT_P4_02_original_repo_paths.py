"""AT-P4-02 (real-repo): foreign-repo paths and unresolved vars must not enter MCP config."""
import io
import json
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
ISOLATED_PATH = r"C:\Users\rober\Projects\v-horseshoe-v2-isolated-20261126"
UNRESOLVED = re.compile(r"\$\{[A-Za-z_][A-Za-z0-9_]*\}")
SUPPORTED = frozenset({"WORKSPACE_ROOT"})


def _servers():
    d = json.loads((REPO / "swarm_config.json").read_text(encoding="utf-8"))
    return d.get("mcp_servers", {})


def _strings(node):
    if isinstance(node, str):
        yield node
    elif isinstance(node, list):
        for v in node:
            yield from _strings(v)
    elif isinstance(node, dict):
        for v in node.values():
            yield from _strings(v)


def test_AT_P4_02_foreign_repo_paths_do_not_enter_mcp_config():
    bad = [(n, s[:100]) for n, c in _servers().items()
           for s in _strings(c) if ISOLATED_PATH.lower() in s.lower()]
    assert not bad, bad[:5]


def test_AT_P4_02_unresolved_vars_fail_closed():
    bad = [(n, m.group(0)) for n, c in _servers().items()
           for m in UNRESOLVED.finditer(json.dumps(c)) if m.group(0)[2:-1] not in SUPPORTED]
    assert not bad, bad[:5]


def test_AT_P4_02_no_google_calendar_reintroduced():
    assert "calendar" not in json.dumps(_servers()).lower()