"""Regression tests for MCP child-process environment isolation.

This suite proves the *environment membrane* around external MCP servers:
each child receives the SDK's credential-free platform defaults plus only the
variables its own config entry names. It does not prove filesystem, identity
or network isolation - children still run as the user.

SCOPE NOTE: these tests protect against configuration mistakes (a typo or a
copy-pasted entry widening a server's environment), not against an actor who
can edit swarm_config.json or the launch code itself.

Fabricated credentials only; no real server is started and no network is used.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

import swarm_os.lib.mcp.mcp_client as mcp_client
from swarm_os.lib.mcp.mcp_client import (
    ExternalMCPClientManager,
    _McpEnvError,
    _resolve_server_env,
)

CREDENTIAL_KEY_RE = re.compile(r"API_KEY|_TOKEN|TOKEN_|SECRET|PASSWORD|OAUTH")
REPO_ROOT = Path(__file__).resolve().parents[1]


def _base_overlay() -> dict:
    """The resolver's own contributions, computed the same way it does."""
    expected = {"PYTHON_DOTENV_DISABLED": "1"}
    for key in ("COMSPEC", "TMP"):
        if os.environ.get(key):
            expected[key] = os.environ[key]
    return expected


# ---------------------------------------------------------------------------
# T-1 .. T-5: inheritance, allowlists, isolation, required credentials
# ---------------------------------------------------------------------------


def test_t01_default_child_env_has_no_credentials(monkeypatch):
    monkeypatch.setenv("FAKE_OPENAI_API_KEY", "fake-openai")
    monkeypatch.setenv("FAKE_TELEGRAM_TOKEN", "fake-telegram")

    overlay = _resolve_server_env("sqlite", {})

    assert not [k for k in overlay if CREDENTIAL_KEY_RE.search(k)]
    assert "FAKE_OPENAI_API_KEY" not in overlay
    assert overlay == _base_overlay()


def test_t02_only_allowlisted_credentials_passed(monkeypatch):
    monkeypatch.setenv("FIRECRAWL_API_KEY", "fake-firecrawl")
    monkeypatch.setenv("OPENAI_API_KEY", "fake-openai")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "fake-telegram")

    overlay = _resolve_server_env(
        "firecrawl",
        {"env_allowlist": ["FIRECRAWL_API_KEY"], "env_required": ["FIRECRAWL_API_KEY"]},
    )

    assert overlay["FIRECRAWL_API_KEY"] == "fake-firecrawl"
    assert "OPENAI_API_KEY" not in overlay
    assert "TELEGRAM_BOT_TOKEN" not in overlay


def test_t03_servers_do_not_share_credentials(monkeypatch):
    monkeypatch.setenv("FIRECRAWL_API_KEY", "fake-firecrawl")
    monkeypatch.setenv("GITHUB_TOKEN", "fake-github")

    firecrawl = _resolve_server_env(
        "firecrawl", {"env_allowlist": ["FIRECRAWL_API_KEY"]}
    )
    github = _resolve_server_env(
        "github", {"env_map": {"GITHUB_PERSONAL_ACCESS_TOKEN": "GITHUB_TOKEN"}}
    )

    assert "GITHUB_PERSONAL_ACCESS_TOKEN" not in firecrawl
    assert "GITHUB_TOKEN" not in firecrawl
    assert "FIRECRAWL_API_KEY" not in github


def test_t04_required_present_is_returned(monkeypatch):
    monkeypatch.setenv("FAKE_REQUIRED", "fake-value")
    overlay = _resolve_server_env(
        "any", {"env_allowlist": ["FAKE_REQUIRED"], "env_required": ["FAKE_REQUIRED"]}
    )
    assert overlay["FAKE_REQUIRED"] == "fake-value"


def test_t05_missing_required_raises_with_names_only(monkeypatch):
    monkeypatch.delenv("FAKE_REQUIRED_ABSENT", raising=False)
    monkeypatch.setenv("FAKE_SECRET_VALUE", "fake-do-not-leak")

    with pytest.raises(_McpEnvError) as excinfo:
        _resolve_server_env(
            "github",
            {"env_required": ["FAKE_REQUIRED_ABSENT"]},
        )

    message = str(excinfo.value)
    assert "FAKE_REQUIRED_ABSENT" in message
    assert "github" in message
    assert "fake-do-not-leak" not in message


# ---------------------------------------------------------------------------
# T-6: GitHub alias precedence (four truth-table rows)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "child,parent,expected,expect_error",
    [
        ("child-token", "parent-token", "child-token", False),
        ("child-token", None, "child-token", False),
        (None, "parent-token", "parent-token", False),
        (None, None, None, True),
    ],
)
def test_t06_env_map_child_precedence(monkeypatch, child, parent, expected, expect_error):
    for name, value in (
        ("GITHUB_PERSONAL_ACCESS_TOKEN", child),
        ("GITHUB_TOKEN", parent),
    ):
        if value is None:
            monkeypatch.delenv(name, raising=False)
        else:
            monkeypatch.setenv(name, value)

    cfg = {
        "env_map": {"GITHUB_PERSONAL_ACCESS_TOKEN": "GITHUB_TOKEN"},
        "env_required": ["GITHUB_PERSONAL_ACCESS_TOKEN"],
    }

    if expect_error:
        with pytest.raises(_McpEnvError):
            _resolve_server_env("github", cfg)
        return

    overlay = _resolve_server_env("github", cfg)
    assert overlay["GITHUB_PERSONAL_ACCESS_TOKEN"] == expected
    assert "GITHUB_TOKEN" not in overlay


# ---------------------------------------------------------------------------
# T-7 .. T-8: SDK defaults and the dotenv guard
# ---------------------------------------------------------------------------


def test_t07_sdk_default_environment_is_credential_free(monkeypatch):
    from mcp.client.stdio import get_default_environment

    monkeypatch.setenv("FAKE_TOKEN_FOR_DEFAULTS", "fake-value")
    defaults = get_default_environment()

    assert "FAKE_TOKEN_FOR_DEFAULTS" not in defaults
    assert not [k for k in defaults if CREDENTIAL_KEY_RE.search(k)]
    assert {"PATH", "TEMP", "USERPROFILE"} <= set(defaults)


def test_t08_dotenv_disabled_in_every_overlay(monkeypatch):
    monkeypatch.setenv("PYTHON_DOTENV_DISABLED", "0")
    for cfg in ({}, {"env_allowlist": []}, {"env": {"FOO": "bar"}}):
        overlay = _resolve_server_env("any", cfg)
        assert overlay["PYTHON_DOTENV_DISABLED"] == "1"


# ---------------------------------------------------------------------------
# T-9 .. T-10: single launch site, base overlay membership
# ---------------------------------------------------------------------------


def test_t09a_single_stdio_call_site_uses_resolver():
    source = Path(mcp_client.__file__).read_text(encoding="utf-8")
    assert source.count("stdio_client(") == 1
    assert "_merge_env" not in source
    assert "env=_resolve_server_env(name, cfg)" in source


def test_t09b_config_only_entry_resolves_to_base(monkeypatch):
    overlay = _resolve_server_env("brand_new", {"command": "npx", "args": []})
    assert overlay == _base_overlay()


def test_t10_base_overlay_contains_only_expected_entries(monkeypatch):
    overlay = _resolve_server_env("any", {})
    assert set(overlay) == set(_base_overlay())
    for forbidden in (
        "OS",
        "PROGRAMDATA",
        "PROGRAMFILES",
        "NUMBER_OF_PROCESSORS",
        "WINDIR",
        "PYTHONPATH",
        "NODE_OPTIONS",
    ):
        assert forbidden not in overlay


# ---------------------------------------------------------------------------
# T-11 .. T-12: diagnostics and tracked configuration
# ---------------------------------------------------------------------------


def test_t11_no_secret_value_in_logs_or_errors(monkeypatch, caplog):
    monkeypatch.setenv("FAKE_API_KEY", "fake-super-secret-value")
    caplog.set_level("DEBUG")

    overlay = _resolve_server_env("any", {"env_allowlist": ["FAKE_API_KEY"]})
    assert overlay["FAKE_API_KEY"] == "fake-super-secret-value"

    with pytest.raises(_McpEnvError) as excinfo:
        _resolve_server_env("any", {"env_required": ["FAKE_MISSING"]})

    assert "fake-super-secret-value" not in caplog.text
    assert "fake-super-secret-value" not in str(excinfo.value)
    assert "FAKE_API_KEY" in caplog.text  # names are fine


def test_t12_swarm_config_has_no_secret_values():
    config = json.loads((REPO_ROOT / "swarm_config.json").read_text(encoding="utf-8"))
    for name, entry in config["mcp_servers"].items():
        for key, value in (entry.get("env") or {}).items():
            assert value == "", f"{name}.env[{key}] must not hold a literal secret"
        for key in entry.get("env_allowlist") or []:
            assert re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key), f"{name}: bad allowlist {key!r}"
        for child, parent in (entry.get("env_map") or {}).items():
            assert re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", child)
            assert re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", parent)


# ---------------------------------------------------------------------------
# T-13: reserved names, case folding, prefixes and collisions
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "cfg,forbidden",
    [
        ({"env_allowlist": ["Path"]}, "PATH"),
        ({"env_allowlist": ["SystemRoot"]}, "SYSTEMROOT"),
        ({"env": {"PATH": "C:\\evil"}}, "PATH"),
        ({"env": {"NODE_OPTIONS": "--require evil"}}, "NODE_OPTIONS"),
        ({"env": {"NODE_TLS_REJECT_UNAUTHORIZED": "0"}}, "NODE_TLS_REJECT_UNAUTHORIZED"),
        ({"env_allowlist": ["npm_config_registry"]}, "NPM_CONFIG_REGISTRY"),
        ({"env_allowlist": ["UV_INDEX_URL"]}, "UV_INDEX_URL"),
        ({"env": {"PYTHONPATH": "C:\\evil"}}, "PYTHONPATH"),
        ({"env": {"PYTHONUSERBASE": "C:\\evil"}}, "PYTHONUSERBASE"),
        ({"env": {"HTTPS_PROXY": "http://evil"}}, "HTTPS_PROXY"),
        ({"env": {"SSL_CERT_FILE": "C:\\evil.pem"}}, "SSL_CERT_FILE"),
        ({"env": {"NODE_EXTRA_CA_CERTS": "C:\\evil.pem"}}, "NODE_EXTRA_CA_CERTS"),
    ],
)
def test_t13_reserved_names_are_rejected(monkeypatch, cfg, forbidden):
    monkeypatch.setenv("PATH", os.environ.get("PATH", "C:\\Windows"))
    monkeypatch.setenv("PYTHON_DOTENV_DISABLED", "0")

    overlay = _resolve_server_env("any", cfg)

    assert forbidden not in overlay
    assert overlay["PYTHON_DOTENV_DISABLED"] == "1"


def test_t13_reserved_final_pass_cannot_be_overridden(monkeypatch):
    """The mitigation and platform plumbing survive any config attempt."""
    monkeypatch.setenv("PYTHON_DOTENV_DISABLED", "0")
    monkeypatch.setenv("PATH", "C:\\evil-path")

    overlay = _resolve_server_env(
        "any",
        {
            "env": {"PYTHON_DOTENV_DISABLED": "0"},
            "env_required": ["PYTHON_DOTENV_DISABLED"],
            "env_map": {"ComSpec": "PATH"},
        },
    )

    assert overlay["PYTHON_DOTENV_DISABLED"] == "1"
    assert overlay["COMSPEC"] == os.environ.get("COMSPEC")
    assert overlay["COMSPEC"] != "C:\\evil-path"


def test_t13_collision_keeps_first_and_rejects_second():
    overlay = _resolve_server_env("any", {"env": {"foo": "first", "FOO": "second"}})
    assert overlay["FOO"] == "first"
    assert [k for k in overlay if k.upper() == "FOO"] == ["FOO"]


def test_t13_mixed_case_allowed_name_is_normalised(monkeypatch):
    monkeypatch.setenv("FIRECRAWL_API_KEY", "fake-case-value")
    overlay = _resolve_server_env("firecrawl", {"env_allowlist": ["firecrawl_api_key"]})
    assert overlay["FIRECRAWL_API_KEY"] == "fake-case-value"


# ---------------------------------------------------------------------------
# T-14 .. T-15, T-17: manager integration, immutability, continuation
# ---------------------------------------------------------------------------


def _install_fakes(monkeypatch, captured):
    class _StreamCM:
        def __init__(self, params):
            self._params = params

        async def __aenter__(self):
            captured.append(self._params)
            return (object(), object())

        async def __aexit__(self, *exc):
            return False

    class _FakeSession:
        def __init__(self, *args):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return False

        async def initialize(self):
            return None

        async def list_tools(self):
            return SimpleNamespace(
                tools=[SimpleNamespace(name="tool_ok", description="d", input_schema={})]
            )

    monkeypatch.setattr(mcp_client, "stdio_client", lambda params: _StreamCM(params))
    monkeypatch.setattr(mcp_client, "ClientSession", _FakeSession)


def test_t14_manager_passes_resolved_env(monkeypatch, tmp_path):
    monkeypatch.setenv("FIRECRAWL_API_KEY", "fake-manager-value")
    config = {
        "mcp_servers": {
            "firecrawl": {
                "command": "npx",
                "args": ["-y", "firecrawl-mcp"],
                "env_allowlist": ["FIRECRAWL_API_KEY"],
            }
        }
    }
    path = tmp_path / "swarm_config.json"
    path.write_text(json.dumps(config), encoding="utf-8")

    captured = []
    _install_fakes(monkeypatch, captured)
    manager = ExternalMCPClientManager(config_path=str(path))
    tools = asyncio.run(manager.start())

    assert len(captured) == 1
    assert captured[0].env["FIRECRAWL_API_KEY"] == "fake-manager-value"
    assert not [k for k in captured[0].env if CREDENTIAL_KEY_RE.search(k) and k != "FIRECRAWL_API_KEY"]
    assert [t["name"] for t in tools] == ["tool_ok"]


def test_t15_resolver_does_not_mutate_inputs():
    cfg = {
        "env_allowlist": ["FIRECRAWL_API_KEY"],
        "env_map": {"A": "B"},
        "env": {"C": "d"},
        "env_required": ["C"],
    }
    snapshot = json.loads(json.dumps(cfg))
    _resolve_server_env("any", cfg)
    assert cfg == snapshot


def test_t17_missing_required_skips_only_that_server(monkeypatch, tmp_path, caplog):
    monkeypatch.delenv("FAKE_REQUIRED_ABSENT", raising=False)
    config = {
        "mcp_servers": {
            "failing": {
                "command": "npx",
                "args": ["-y", "x"],
                "env_allowlist": [],
                "env_required": ["FAKE_REQUIRED_ABSENT"],
            },
            "healthy": {"command": "npx", "args": ["-y", "y"], "env_allowlist": []},
        }
    }
    path = tmp_path / "swarm_config.json"
    path.write_text(json.dumps(config), encoding="utf-8")

    captured = []
    _install_fakes(monkeypatch, captured)
    manager = ExternalMCPClientManager(config_path=str(path))
    caplog.set_level("DEBUG")

    tools = asyncio.run(manager.start())

    # 1. startup returned normally
    # 2. only the healthy server contributed tools
    assert [t["server"] for t in tools] == ["healthy"]
    # 3. session accounting
    assert set(manager.sessions) == {"healthy"}
    # 4. exactly one child launch, for the healthy server
    assert len(captured) == 1
    # 5. the failure was diagnosable by name
    assert "failing" in caplog.text
    assert "FAKE_REQUIRED_ABSENT" in caplog.text
