"""mcp:* dispatch through the LEGACY /tools/execute path.

Regression/contract tests for the capability-gated MCP branch in
``swarm_os.agent_runtime.call_tool`` + ``swarm_os/api/routes.execute_tool``:

* ``mcp:<server>:<tool>`` capabilities delegate to the runtime_v2
  pre-action authorization gate (``tool_executor.run``) so the SAME policy
  (time-boxed trust grants, DENY-final, ALWAYS_CONFIRM, SWARM_F1_OFFLINE_MCP)
  governs the legacy endpoint;
* unregistered server/tool and unknown capabilities surface as 404;
* DENY / approval-flow outcomes surface as 403;
* the capability NAME is authoritative (server/tool never come from payload).

Isolation contract (see AGENTS.md §3.6):
  - REAL repo root ``test.db`` is hashed before and after the module run and
    asserted unchanged;
  - the real ``data/events/events.jsonl`` and ``data/.swarm_api_token`` are
    additionally hashed and asserted unchanged;
  - a scratch ``swarm_config.json`` (copied from the real one, sqlite args db
    path rewritten to a TEMP db, servers limited to ``sqlite`` + ``serena``)
    is used via the ``SWARM_MCP_CONFIG`` seam;
  - ``SWARM_TRUST_GRANTS`` points at a scratch grants file;
  - ``EventStore`` is redirected to a temp events dir (construction in
    ``swarm_os.app.main.lifespan`` is hardcoded to ``data/events`` with no env
    override — verified in source — so the module fixture monkeypatches the
    store class instead);
  - no production writer is ever engaged.
"""

import asyncio
import hashlib
import importlib
import json
import os
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from swarm_os.app.main import app

REPO_ROOT = Path(__file__).resolve().parents[1]
REAL_TEST_DB = REPO_ROOT / "test.db"
REAL_SWARM_CONFIG = REPO_ROOT / "swarm_config.json"

AGENT_TOKEN = "hrm-test-agent"
READONLY_TOKEN = "hrm-test-ro"

# Real stores that must never be touched by this module. The brief requires
# test.db; the data/ tree + token file are extra diligence (events, tokens).
_REAL_STORES = (
    REPO_ROOT / "test.db",
    REPO_ROOT / "data",
    REPO_ROOT / "data" / ".swarm_api_token",
)

_ENV_SET = {
    "SWARM_API_TOKEN_AGENT": AGENT_TOKEN,
    "SWARM_API_TOKEN_READONLY": READONLY_TOKEN,
    # Admin/console are pinned too so _bootstrap_tokens() never writes a
    # generated token file into the real data/ dir.
    "SWARM_API_TOKEN_ADMIN": "hrm-test-admin",
    "SWARM_API_TOKEN_CONSOLE": "hrm-test-console",
}
# DATA_DIR / EVENTS_DIR are set to temp dirs per the brief; a source grep
# shows no consumer of either in swarm_os (they are inert), and EventStore is
# redirected directly below.
_ENV_ABSENT = ("SWARM_F1_OFFLINE_MCP", "SWARM_F1_NO_WEB_TOOLS")


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _walk_hashes(path: Path) -> dict:
    """path -> sha256 for every file under ``path`` ({} if absent).

    Accepts a single file too (hash keyed by its name).
    """
    if not path.exists():
        return {}
    if path.is_file():
        return {path.name: _sha256(path)}
    out = {}
    for p in sorted(path.rglob("*")):
        if p.is_file():
            try:
                out[str(p.relative_to(path))] = _sha256(p)
            except OSError:
                continue
    return out


@pytest.fixture(scope="module", autouse=True)
def _guard_real_state():
    """Hash the REAL stores before/after the module; fail the suite on change.

    test.db (brief) plus the whole data/ tree (children + hashes) and the
    bootstrap token file. This catches ANY real-repo data/ write — including
    data/events/events.jsonl created via the app-lifespan EventStore — during
    the module window.

    Ambient-write attribution: a LIVE production backend (uvicorn
    swarm_os.app.main:app, port 8000) was observed running on this host while
    the suite executes; its TaskSchedulerDaemon rewrites
    data/events/task_scheduler_heartbeat.json in real time. That single file's
    CONTENT is therefore allowlisted below (its presence in the file set is
    still enforced). Any OTHER change or any new/removed file fails the
    suite; events.jsonl (mine) must be byte-identical.
    """
    real_events_dir = REPO_ROOT / "data" / "events"
    _live_backend_heartbeats = {"task_scheduler_heartbeat.json"}

    def _events_map():
        return {
            p.name: _sha256(p)
            for p in real_events_dir.glob("*")
            if p.is_file()
        }

    before = {str(p): _walk_hashes(p) for p in _REAL_STORES if p.exists()}
    events_before = _events_map() if real_events_dir.exists() else None
    yield
    after = {str(p): _walk_hashes(p) for p in _REAL_STORES if p.exists()}
    events_after = _events_map() if real_events_dir.exists() else None
    assert set(before) == set(after), (
        f"a real store appeared/disappeared during the module: "
        f"before={sorted(before)} after={sorted(after)}"
    )
    for p, hashes in before.items():
        if str(p) == str(REPO_ROOT / "data"):
            # data/ tree: no new/removed files anywhere; content identical
            # except the live backend's own heartbeat file.
            assert set(hashes) == set(after[p]), (
                f"a data/ file appeared/disappeared during the module: "
                f"before={sorted(hashes)} after={sorted(after[p])}"
            )
            for rel, h in hashes.items():
                if Path(rel).name in _live_backend_heartbeats:
                    continue
                assert after[p][rel] == h, f"REAL data/ file mutated: {rel}"
        else:
            assert after[p] == hashes, f"REAL store mutated during tests: {p}"
    # Addendum 4 isolation guard: real data/events file SET identical and
    # events.jsonl byte-identical (contents of the live heartbeat may drift).
    assert events_before == events_after or (
        events_before is not None
        and set(events_before) == set(events_after)
        and all(
            events_before[k] == events_after[k]
            for k in events_before
            if k != "task_scheduler_heartbeat.json"
        )
    ), f"REAL data/events changed: {events_before} -> {events_after}"


@pytest.fixture(scope="module", autouse=True)
def mcp_scratch_env(tmp_path_factory):
    """Module-scope env + scratch stores for this module.

    Stands in for the brief's fixture (env is set here rather than strictly
    before ``swarm_os.app.main`` import because the session conftest already
    imports it; every env-sensitive global used by the tested path is resolved
    at call time except ``trust_ledger._GRANTS_PATH``, which the per-test
    ``_fresh_grants`` fixture pins explicitly).
    """
    scratch = tmp_path_factory.mktemp("mcp_dispatch_scratch")
    grants = scratch / "grants.json"
    grants.write_text("{}", encoding="utf-8")
    data_dir = scratch / "data"

    real = json.loads(REAL_SWARM_CONFIG.read_text(encoding="utf-8"))
    sqlite_cfg = real["mcp_servers"]["sqlite"]
    real_db_arg = Path(sqlite_cfg["args"][-1])
    assert os.path.normcase(str(real_db_arg)) == os.path.normcase(str(REAL_TEST_DB)), (
        f"expected sqlite args[-1] to be the repo test.db, got {real_db_arg!r}"
    )
    scratch_db = scratch / "scratch.db"
    sqlite_cfg = {
        "command": sqlite_cfg["command"],
        "args": sqlite_cfg["args"][:-1] + [str(scratch_db)],
        "env_allowlist": sqlite_cfg.get("env_allowlist", []),
    }
    serena_cfg = real["mcp_servers"]["serena"]
    scratch_config = {
        "caution_level": real.get("caution_level", "HIGH"),
        "retry_limit": real.get("retry_limit", 3),
        "mcp_servers": {
            "sqlite": sqlite_cfg,
            "serena": serena_cfg,
        },
    }
    config_path = scratch / "swarm_config.json"
    config_path.write_text(json.dumps(scratch_config), encoding="utf-8")

    saved = {}
    for k, v in _ENV_SET.items():
        saved[k] = os.environ.get(k)
        os.environ[k] = v
    for k in _ENV_ABSENT:
        saved[k] = os.environ.pop(k, None)
    os.environ["SWARM_MCP_CONFIG"] = str(config_path)
    os.environ["SWARM_TRUST_GRANTS"] = str(grants)
    os.environ["DATA_DIR"] = str(data_dir)
    os.environ["EVENTS_DIR"] = str(data_dir / "events")
    # The app lifespan starts TaskSchedulerDaemon, which writes its heartbeat
    # to data/events/task_scheduler_heartbeat.json immediately on boot. It
    # honours the PATH-only seam SWARM_TASK_SCHEDULER_HEARTBEAT_FILE
    # (task_scheduler.py:482,515) — redirect it so no real-repo data/ write
    # happens even though the daemon runs inside each TestClient lifespan.
    os.environ["SWARM_TASK_SCHEDULER_HEARTBEAT_FILE"] = str(
        data_dir / "events" / "task_scheduler_heartbeat.json"
    )

    # EventStore is constructed from settings.events_dir in the app lifespan —
    # the seam change (main.py:151 EventStore(get_settings().events_dir)). The
    # settings object is lru_cached (core/settings.py:53), so clear the cache
    # AFTER setting EVENTS_DIR so the next lifespan resolves the scratch dir,
    # and clear again at teardown so later modules get the ambient default.
    from swarm_os.core.settings import get_settings

    get_settings.cache_clear()

    try:
        yield {
            "config": config_path,
            "grants": grants,
            "db": scratch_db,
            "events": data_dir / "events",
            "data": data_dir,
        }
    finally:
        for k, v in _ENV_SET.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        for k in _ENV_ABSENT:
            if saved.get(k) is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = saved[k]
        for k in ("SWARM_MCP_CONFIG", "SWARM_TRUST_GRANTS", "DATA_DIR", "EVENTS_DIR",
                  "SWARM_TASK_SCHEDULER_HEARTBEAT_FILE"):
            os.environ.pop(k, None)
        get_settings.cache_clear()


@pytest.fixture(autouse=True)
def _fresh_grants(monkeypatch, mcp_scratch_env):
    """Pin trust_ledger's grants file to the scratch file and clear it per test."""
    tl = importlib.import_module("swarm_os.services.trust_ledger")
    grants_path = Path(mcp_scratch_env["grants"])
    monkeypatch.setattr(tl, "_GRANTS_PATH", grants_path)
    grants_path.write_text("{}", encoding="utf-8")
    return tl


@pytest.fixture(autouse=True)
def global_mcp_manager_mock():
    """Shadow of the tests/conftest.py autouse fixture of the same name.

    The conftest version replaces the MCP manager with a MagicMock whose
    ``cached_tools`` is empty — that would make every mcp:* capability 404.
    This module exercises the REAL external MCP servers (sqlite, serena)
    against a scratch config, so the shadow installs no mock.
    """
    yield


@pytest.fixture(autouse=True)
def _auto_auth_test_client():
    """Shadow of the tests/conftest.py autouse fixture of the same name.

    The conftest version auto-injects the suite's fixed API key into every
    TestClient; this module must authenticate EXPLICITLY per scenario
    (including a genuine no-token 401), so the shadow installs no header.
    """
    yield


@pytest.fixture
def client():
    """TestClient whose portal hosts the REAL MCP manager for this test.

    The manager's full lifecycle (start -> serve -> stop) runs inside ONE
    portal task (``_mcp_owner``). Reasons:
      * the app-lifespan ``_mcp_init`` background task sets the module-global
        ``_mcp_manager`` BEFORE its ``start()`` finishes, so a lazily-shared
        manager appears half-started to callers;
      * the MCP SDK's ``stdio_client`` cancel scope is task-bound — entering
        it in one task and closing it in another raises
        "Attempted to exit cancel scope in a different task". One owner task
        avoids both.
    ``get_mcp_manager`` is patched to return the current module global so the
    lifespan init finds ``None`` (no competing spawn) and tool_executor
    dispatch finds the owner's started manager.
    """
    from runtime_v2.services import tool_executor as te
    from swarm_os.lib.mcp.mcp_client import ExternalMCPClientManager

    te._mcp_manager = None

    async def _get_manager_global():
        return te._mcp_manager

    with patch.object(te, "get_mcp_manager", _get_manager_global), patch(
        "swarm_os.app.main.get_mcp_manager", _get_manager_global, create=True
    ):
        # Host header: the working tree's host_origin_enforcement middleware
        # (uncommitted main.py change) rejects TestClient's default
        # "Host: testserver" with 403; send a whitelisted Host on every request.
        with TestClient(app, headers={"host": "127.0.0.1:8000"}) as c:
            state = {}

            def _make_events():
                state["ready"] = asyncio.Event()
                state["go"] = asyncio.Event()
                state["stopped"] = asyncio.Event()
                state["error"] = None

            c.portal.call(_make_events)

            async def _mcp_owner():
                try:
                    mgr = ExternalMCPClientManager()
                    await mgr.start()
                    te._mcp_manager = mgr
                    state["ready"].set()
                    await state["go"].wait()
                    await mgr.stop()
                except BaseException as exc:  # surface owner failures to the fixture
                    state["error"] = exc
                finally:
                    te._mcp_manager = None
                    state["stopped"].set()

            c.portal.start_task_soon(_mcp_owner)
            c.portal.call(state["ready"].wait)
            if state["error"] is not None:
                raise state["error"]

            # The branch under test validates registration against the manager's
            # loaded tools, so require the servers the scenarios depend on.
            loaded = {f"{t['server']}:{t['name']}" for t in te.get_loaded_mcp_tools()}
            assert {"sqlite:read_query", "serena:find_symbol"} <= loaded, (
                f"scratch MCP servers did not load; got {sorted(loaded)}"
            )
            yield c

            c.portal.call(state["go"].set)
            try:
                c.portal.call(state["stopped"].wait)
            except Exception:  # pragma: no cover - owner shutdown is best-effort
                pass


def _post(client, capability, payload, token=None):
    headers = {} if token is None else {"X-API-Key": token}
    return client.post(
        "/tools/execute",
        json={"capability": capability, "payload": payload},
        headers=headers,
    )


def test_granted_read_only_dispatch_ok(client, _fresh_grants):
    """(a) granted read-only: mcp:sqlite:read_query SELECT 1 -> 200, result 1."""
    _fresh_grants.grant("mcp:sqlite:read_query", 3600)
    resp = _post(
        client,
        "mcp:sqlite:read_query",
        {"query": "SELECT 1 AS one"},
        token=AGENT_TOKEN,
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["status"] == "success"
    assert body["capability"] == "mcp:sqlite:read_query"
    assert "1" in json.dumps(body["data"])


def test_ungranted_state_changing_is_403(client, _fresh_grants, mcp_scratch_env):
    """(b) un-granted state-changing write -> 403, and the scratch db is untouched."""
    scratch_db = Path(mcp_scratch_env["db"])
    before = _sha256(scratch_db)
    resp = _post(
        client,
        "mcp:sqlite:write_query",
        {"query": "CREATE TABLE hacked(x INTEGER)"},
        token=AGENT_TOKEN,
    )
    assert resp.status_code == 403, resp.text
    assert resp.json()["detail"] == "approval required"
    assert _sha256(scratch_db) == before, "scratch db changed without approval"


def test_offline_deny_is_final(client, _fresh_grants, monkeypatch):
    """(c) SWARM_F1_OFFLINE_MCP=1 DENYs a non-serena tool even WITH a grant."""
    monkeypatch.setenv("SWARM_F1_OFFLINE_MCP", "1")
    _fresh_grants.grant("mcp:sqlite:read_query", 3600)
    resp = _post(
        client,
        "mcp:sqlite:read_query",
        {"query": "SELECT 1"},
        token=AGENT_TOKEN,
    )
    # DENY is final — not ALLOW, not even CONFIRM-with-pending.
    assert resp.status_code == 403, resp.text
    assert resp.json()["detail"] == "approval required"


def test_broad_grant_does_not_open_serena(client, _fresh_grants):
    """(d) a broad mcp grant must NOT relax the serena ALWAYS_CONFIRM ops."""
    _fresh_grants.grant("mcp", 3600)
    resp = _post(
        client,
        "mcp:serena:find_symbol",
        {"symbol": "main", "context": "file"},
        token=AGENT_TOKEN,
    )
    assert resp.status_code == 403, resp.text
    assert resp.json()["detail"] == "approval required"


def test_unknown_capability_404(client):
    """(e) a non-mcp unknown capability is not found -> 404."""
    resp = _post(client, "no_such_capability", {}, token=AGENT_TOKEN)
    assert resp.status_code == 404, resp.text
    assert "not found" in resp.json()["detail"].lower()


def test_unregistered_server_tool_404(client):
    """(f) unregistered mcp server/tool is not found -> 404 (never dispatched)."""
    resp = _post(client, "mcp:noserver:notool", {}, token=AGENT_TOKEN)
    assert resp.status_code == 404, resp.text
    assert "not found" in resp.json()["detail"].lower()


def test_scope_negatives(client):
    """G(g) no token -> 401; readonly token on /tools/execute -> 403."""
    resp = _post(client, "mcp:sqlite:read_query", {"query": "SELECT 1"})
    assert resp.status_code == 401, resp.text

    resp = _post(
        client,
        "mcp:sqlite:read_query",
        {"query": "SELECT 1"},
        token=READONLY_TOKEN,
    )
    assert resp.status_code == 403, resp.text


def test_tool_level_error_envelope(client, _fresh_grants):
    """(h) a registered tool with invalid/empty args dispatches a tool-level error.

    The sqlite server returns a JSON-RPC error content item for a missing
    required argument; run() wraps every *dispatched* outcome in the same
    envelope, so the response is NOT 401/403 and carries the error text.
    Recorded status: 200 (dispatched result returned as-is).
    """
    _fresh_grants.grant("mcp:sqlite:read_query", 3600)
    resp = _post(client, "mcp:sqlite:read_query", {}, token=AGENT_TOKEN)
    assert resp.status_code not in (401, 403), resp.text
    assert resp.status_code == 200, resp.text
    data = resp.json()["data"]
    assert "ok" in data
    rendered = json.dumps(data)
    assert "error" in rendered.lower(), rendered


def _read_scratch_events(mcp_scratch_env):
    """Read the redirected (scratch) events.jsonl written by the app-env seam."""
    path = Path(mcp_scratch_env["events"]) / "events.jsonl"
    out = []
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def test_audit_emits_authorization_and_tool_result(client, _fresh_grants, mcp_scratch_env):
    """(i) granted mcp read -> audit round trip on the legacy surface.

    The routes layer (execute_tool, mcp:* only) appends EventEnvelopes to
    runtime.event_store: an "authorization" (allowed) + a "tool_result". The
    same event_ids must be served by GET /events (the operator's round trip).
    """
    _fresh_grants.grant("mcp:sqlite:read_query", 3600)
    resp = _post(
        client,
        "mcp:sqlite:read_query",
        {"query": "SELECT 1"},
        token=AGENT_TOKEN,
    )
    assert resp.status_code == 200, resp.text

    stored = _read_scratch_events(mcp_scratch_env)
    authz = [
        e
        for e in stored
        if e["event_type"] == "authorization"
        and e["source"] == "tools_execute"
        and e["payload"].get("capability") == "mcp:sqlite:read_query"
    ]
    results = [
        e
        for e in stored
        if e["event_type"] == "tool_result"
        and e["source"] == "tools_execute"
        and e["payload"].get("capability") == "mcp:sqlite:read_query"
    ]
    assert len(authz) >= 1, f"no authorization event in scratch store: {stored[-5:]}"
    assert len(results) >= 1, f"no tool_result event in scratch store: {stored[-5:]}"
    last_auth = authz[-1]
    last_result = results[-1]
    assert last_auth["occurred_at"]
    assert last_result["occurred_at"]
    assert last_auth["payload"]["decision"] == "allowed"
    assert last_auth["payload"]["server"] == "sqlite"
    assert last_auth["payload"]["tool"] == "read_query"
    assert last_result["payload"]["ok"] is True

    # REPAIR 2 (D3-Gap2): audit completeness — the verified actor scope rides
    # on BOTH envelopes, and the tool_result carries a 16-hex arguments_digest
    # (never raw argument values).
    assert last_auth["payload"]["scope"] == "agent", last_auth["payload"]
    assert last_result["payload"]["scope"] == "agent", last_result["payload"]
    digest = last_result["payload"].get("arguments_digest", "")
    assert len(digest) == 16 and all(
        c in "0123456789abcdef" for c in digest
    ), f"bad arguments_digest: {digest!r}"
    assert "SELECT 1" not in json.dumps(last_result["payload"]), (  # never raw args
        "tool_result envelope must not carry raw argument values"
    )

    # Correlation: GET /events (agent token) serves the SAME event ids.
    feed = client.get("/events", headers={"X-API-Key": AGENT_TOKEN})
    assert feed.status_code == 200, feed.text
    served_ids = {e["event_id"] for e in feed.json()["events"]}
    assert last_auth["event_id"] in served_ids, "authorization event_id not served"
    assert last_result["event_id"] in served_ids, "tool_result event_id not served"


def test_audit_denial_emits_authorization_event(client, _fresh_grants, mcp_scratch_env):
    """(i/b) un-granted write -> 403 AND an authorization(approval_required) event.

    REPAIR 1 (D3-Gap1): the denial audit must be TRUTHFUL — the route reads the
    actual run() outcome off the exception (exc.audit), so an un-granted write
    (confirmation_required, no dispatch) records exactly decision=approval_required
    with policy=CONFIRM, not a relabeled DENY and not a guessed CONFIRM. A hard
    policy DENY keeps decision=denied (covered by the offline test).
    """
    resp = _post(
        client,
        "mcp:sqlite:write_query",
        {"query": "CREATE TABLE t(x INTEGER)"},
        token=AGENT_TOKEN,
    )
    assert resp.status_code == 403, resp.text

    stored = _read_scratch_events(mcp_scratch_env)
    denials = [
        e
        for e in stored
        if e["event_type"] == "authorization"
        and e["source"] == "tools_execute"
        and e["payload"].get("capability") == "mcp:sqlite:write_query"
    ]
    assert len(denials) >= 1, f"no denial event in scratch store: {stored[-5:]}"
    last = denials[-1]
    assert last["payload"]["decision"] == "approval_required", last["payload"]
    assert last["payload"]["policy"] == "CONFIRM", last["payload"]
    assert last["payload"]["run_id"] == "tools-execute"


def test_mcp_500_path_emits_error_audit(client, _fresh_grants, mcp_scratch_env, monkeypatch):
    """(i/c) a generic 500 from an mcp:* call MUST leave an audit record.

    REPAIR round 10: the generic-except 500 path emitted NO audit event, so an
    mcp capability that died server-side failed silently on the audit surface.
    The fixed path records a tool_result(ok:false, error) BEFORE re-raising
    the 500; the response status is unchanged."""
    import swarm_os.agent_runtime as ar

    _fresh_grants.grant("mcp:sqlite:read_query", 3600)

    async def _boom(self, *args, **kwargs):
        raise RuntimeError("forced runtime failure for 500-path audit")

    monkeypatch.setattr(ar.AgentRuntime, "call_tool", _boom)

    resp = _post(
        client,
        "mcp:sqlite:read_query",
        {"query": "SELECT 1"},
        token=AGENT_TOKEN,
    )
    assert resp.status_code == 500, resp.text  # status semantics unchanged

    stored = _read_scratch_events(mcp_scratch_env)
    results = [
        e
        for e in stored
        if e["event_type"] == "tool_result"
        and e["source"] == "tools_execute"
        and e["payload"].get("capability") == "mcp:sqlite:read_query"
    ]
    assert len(results) >= 1, f"no 500-path tool_result event: {stored[-5:]}"
    last = results[-1]
    assert last["payload"]["ok"] is False
    assert last["payload"]["error"], last["payload"]
    assert last["payload"]["server"] == "sqlite"
    assert last["payload"]["tool"] == "read_query"


def test_tools_advertises_mcp_capabilities(client):
    """The advertised tool surface (GET /tools) must list live mcp:* names."""
    resp = client.get("/tools", headers={"X-API-Key": READONLY_TOKEN})
    assert resp.status_code == 200, resp.text
    caps = resp.json()["capabilities"]
    assert "mcp:sqlite:read_query" in caps, (
        "advertised-vs-executable contract broken: /tools must list the "
        "server's loaded tools"
    )


def test_builtin_capability_still_executes(client):
    """A built-in (non-mcp) capability still runs unchanged via /tools/execute."""
    resp = _post(client, "models", {}, token=AGENT_TOKEN)
    assert resp.status_code == 200, resp.text
    assert resp.json()["data"]["status"] == "success"


def test_offline_deny_audit_is_truthful_denied(
    client, _fresh_grants, mcp_scratch_env, monkeypatch
):
    """(a) REPAIR 1: offline DENY must survive as decision='denied' in the audit.

    SWARM_F1_OFFLINE_MCP=1 + a grant on a non-serena tool must fail closed
    (403). The route's denial event must record decision='denied' with
    policy='DENY' — i.e. the truthful run() outcome propagated through
    exc.audit, NOT the conservative 'approval_required' relabel the route
    used before REPAIR 1. Without this, the audit trail would conceal that a
    hard DENY (not a human-confirmation flow) was what stopped the call.
    """
    monkeypatch.setenv("SWARM_F1_OFFLINE_MCP", "1")
    _fresh_grants.grant("mcp:sqlite:read_query", 3600)
    resp = _post(
        client,
        "mcp:sqlite:read_query",
        {"query": "SELECT 1"},
        token=AGENT_TOKEN,
    )
    assert resp.status_code == 403, resp.text

    stored = _read_scratch_events(mcp_scratch_env)
    denials = [
        e
        for e in stored
        if e["event_type"] == "authorization"
        and e["source"] == "tools_execute"
        and e["payload"].get("capability") == "mcp:sqlite:read_query"
    ]
    assert len(denials) >= 1, f"no deny event in scratch store: {stored[-5:]}"
    last = denials[-1]
    assert last["payload"]["decision"] == "denied", last["payload"]
    assert last["payload"]["policy"] == "DENY", last["payload"]


def test_registration_lookup_is_case_insensitive():
    """(d) REPAIR 3: registry lookup lowercases server/tool names.

    The capability NAME is lowercased before parsing (agent_runtime.py:114),
    so a registry that advertises mixed case ('Sqlite'/'ReadQuery') must still
    resolve capability 'mcp:sqlite:readquery'. Regression covered by direct
    unit call of the mcp branch (client-free): the lookup built from
    get_loaded_mcp_tools() is case-normalized and the tool dispatches.
    """
    import runtime_v2.services.tool_executor as te
    from swarm_os.agent_runtime import AgentRuntime

    async def fake_run(tool_name, payload, **kw):
        assert tool_name == "mcp"
        return {
            "ok": True,
            "result": f"dispatched:{payload['server']}:{payload['tool']}",
        }

    rt = AgentRuntime(config={})
    with patch.object(
        te,
        "get_loaded_mcp_tools",
        return_value=[{"server": "Sqlite", "name": "ReadQuery"}],
    ), patch.object(te, "run", new=fake_run):
        out = asyncio.run(
            rt.call_tool("mcp:sqlite:readquery", {"query": "SELECT 1"})
        )
    assert out["result"] == "dispatched:sqlite:readquery", out

    # Negative: an unregistered name still 404s (KeyError) regardless of case.
    with patch.object(
        te,
        "get_loaded_mcp_tools",
        return_value=[{"server": "Sqlite", "name": "ReadQuery"}],
    ):
        try:
            asyncio.run(rt.call_tool("mcp:sqlite:nosuchtool", {}))
        except KeyError:
            pass
        else:
            raise AssertionError("unregistered tool must raise KeyError (404)")


def test_researcher_first_gate_never_fabricates_a_denial(
    client, _fresh_grants, mcp_scratch_env, monkeypatch
):
    """REPAIR 4: the researcher-first gate is WARN-ONLY — it cannot deny.

    verified in source: ResearcherFirstEnforcer.check_and_delegate always
    returns EnforcementResult(proceed=True) with block_response=None
    (researcher_first_enforcer.py:126-152; docstring: 'warn-only gate … 
    Blocking gate … not yet implemented'). The ALLOW-path block at
    tool_executor.py:1021-1024 is therefore unreachable and no denial marker
    can ever come from that gate; the ONLY DENY envelopes run() can return
    (policy DENY at :1040 and stale-pending DENY at :1071) both carry
    authorization='DENY' already mapped by the mcp branch.

    Asserted contract: a GRANTED (ALLOW) mcp:sqlite:write_query with no
    prior-researcher context still DISPATCHES — the response is 200 with the
    real executed result, never 403, never a 200 ok:False masking an
    authorization denial. The enforcer's WARN ledger is redirected to scratch
    so the warn-side-effect cannot touch real repo data/.
    """
    from runtime_v2.services import tool_executor as te

    # The warn-only path writes a researcher-first ledger entry on repair
    # actions; its DEFAULT path is real data/researcher_first_ledger.jsonl, so
    # redirect the global enforcer instance to the scratch dir for this test
    # (the isolated-event-store rule: no production writer).
    scratch_ledger = Path(mcp_scratch_env["data"]) / "researcher_first_ledger.jsonl"
    if te._ENFORCER is not None:
        monkeypatch.setattr(te._ENFORCER, "ledger_path", scratch_ledger)
        # on_tool_result's post-dispatch ambiguity detection would spawn a
        # real agent (live LLM) for empty DDL output — out of scope here and
        # hermeticity-breaking. The gate assertion under test is
        # check_and_delegate / the HTTP mapping, so only the LLM-spawning
        # side effect is stubbed; check_and_delegate stays the REAL warn-only
        # gate and its ledger write stays real (scratch).
        async def _no_delegate(*args, **kwargs):
            return None

        monkeypatch.setattr(te._ENFORCER, "_delegate_researcher", _no_delegate)

    _fresh_grants.grant("mcp:sqlite:write_query", 3600)
    resp = _post(
        client,
        "mcp:sqlite:write_query",
        {"query": "CREATE TABLE rf_probe(x INTEGER)"},
        token=AGENT_TOKEN,
    )
    # Granted write -> ALLOW -> dispatch. The researcher-first gate is warn-only
    # and must NOT turn this into 403 or into a 200 ok:False denial envelope.
    assert resp.status_code == 200, resp.text
    data = resp.json()["data"]
    assert data.get("ok") is True, data
    assert "authorization" not in json.dumps(data), data