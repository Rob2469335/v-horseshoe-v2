"""Contract tests for the read-only `http-get` runner operation.

Target runner:
  * default: `.opencode/tools/runner.mjs` (after the owner applies `http-get-v1`)
  * override: env `OAEP_RUNNER_PATH` (used to validate the staged bytes before apply)

The negatives are deterministic and need no server. The positive needs the Swarm
backend on loopback:8000; if nothing is listening the test skips (environment), it does
not pass.

Security assertions encoded here mirror the owner's requirements:
  exact host, exact port, EXACT path, GET only, no query/fragment/userinfo,
  no alternate IP spellings, no encoded traversal, and /tools/execute + /generate
  + /api/admin/replay are unreachable.
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
_DEFAULT = REPO / ".opencode" / "tools" / "runner.mjs"
RUNNER = Path(os.environ.get("OAEP_RUNNER_PATH") or _DEFAULT)
_EXPLICIT = bool(os.environ.get("OAEP_RUNNER_PATH"))

pytestmark = pytest.mark.skipif(not RUNNER.is_file(), reason=f"runner absent: {RUNNER}")

# tests/conftest.py installs a global `subprocess.Popen` mock (autouse) so no real MCP
# servers spawn. Capture the genuine class at import time and use it for node.
_REAL_POPEN = subprocess.Popen


def _run(url: str) -> dict:
    p = _REAL_POPEN(
        ["node", str(RUNNER), "http-get", url],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    out, err = p.communicate(timeout=30)
    assert out.strip(), f"runner produced no stdout (stderr={err!r})"
    return json.loads(out)


@pytest.fixture(scope="module", autouse=True)
def _require_http_get():
    out = _run("http://127.0.0.1:8000/health")
    if out.get("exit") == 1 and "unknown operation" in out.get("stderr", ""):
        if _EXPLICIT:
            pytest.fail("OAEP_RUNNER_PATH was set but the runner has no http-get op")
        pytest.skip("http-get not provisioned yet; apply staging/http-get-v1")


def test_positive_health_or_skip_if_server_down():
    out = _run("http://127.0.0.1:8000/health")
    assert out["exit"] == 0, out
    body = json.loads(out["stdout"])
    if body.get("error") == "ECONNREFUSED":
        pytest.skip("backend not listening on 127.0.0.1:8000")
    assert body["status"] == 200
    assert body["method"] == "GET"
    assert body["redirect_followed"] is False
    assert len(body["body_sha256"]) == 64
    assert body["bytes"] > 0


@pytest.mark.parametrize(
    "url,why",
    [
        ("http://127.0.0.1:8000/tools/execute", "path"),   # POST endpoint, must be unreachable
        ("http://127.0.0.1:8000/generate", "path"),        # POST endpoint
        ("http://127.0.0.1:8000/api/admin/replay", "path"),# excluded in v1 (runs live probes)
        ("http://127.0.0.1:8000/status?x=1", "query"),
        ("http://localhost:8000/health", "host"),
        ("http://127.0.0.1:8080/health", "port"),
        ("http://127.0.0.1:8000/../etc", "traversal"),
        ("http://user@127.0.0.1:8000/health", "userinfo"),
        ("https://127.0.0.1:8000/health", "http only"),
        ("http://2130706433:8000/health", "alternate-ip"),
        ("http://127.0.0.1:8000/%2e%2e/health", "encoded"),
        ("http://127.0.0.1:8000/health#frag", "fragment"),
    ],
)
def test_negative_refusals(url, why):
    out = _run(url)
    assert out["exit"] == 3, f"expected scope refusal for {why}: {out}"
    assert out["stderr"].startswith("refused:"), out
