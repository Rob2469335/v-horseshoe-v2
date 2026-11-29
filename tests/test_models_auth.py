"""RT-G3 live-authorized proof (Gate 1): decoy READONLY scope key through the real dependency."""
import importlib

import pytest
from starlette.testclient import TestClient

DECOY = "hrm-decoy-readonly-20261129"


@pytest.fixture()
def client(monkeypatch):
    # least-privilege decoy credential via the documented env channel; real token untouched
    for k in ("SWARM_API_TOKEN", "SWARM_API_KEY", "SWARM_API_TOKEN_ADMIN",
              "SWARM_API_TOKEN_CONSOLE"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("SWARM_API_TOKEN_READONLY", DECOY)
    monkeypatch.setenv("SWARM_API_KEY_READONLY", DECOY)
    import swarm_os.app.main as m
    importlib.reload(m)
    return TestClient(m.app), m


def test_no_credentials_fails_closed(client):
    c, _ = client
    r = c.get("/v1/models")
    assert r.status_code in (401, 403), r.text[:120]


def test_invalid_credential_fails_closed(client):
    c, _ = client
    r = c.get("/v1/models", headers={"Authorization": "Bearer not-the-decoy"})
    assert r.status_code in (401, 403), r.text[:120]


def test_decoy_readonly_reaches_models(client):
    c, _ = client
    r = c.get("/v1/models", headers={"Authorization": "Bearer " + DECOY})
    assert r.status_code == 200, r.text[:160]
    body = r.json()
    assert body.get("object") == "list"
    ids = [m.get("id") for m in body.get("data", [])]
    assert ids, "empty model list"

def test_decoy_readonly_denied_on_admin(client):
    c, _ = client
    r = c.get("/api/admin/run-state", headers={"Authorization": "Bearer " + DECOY})
    assert r.status_code in (401, 403), r.text[:120]