"""RT-G3 regression: backend /v1/models is default-deny; only an authorized scope can list."""
import importlib
from pathlib import Path

import pytest
from starlette.testclient import TestClient

from swarm_os.app import main
importlib.reload(main)


@pytest.fixture()
def client():
    return TestClient(main.app)


def test_models_route_denies_without_credential(client):
    r = client.get("/v1/models")
    # Fail-closed default-deny: 401 (middleware) or 403 (scope dependency) or 503 (auth unconfigured).
    assert r.status_code in (401, 403, 503), r.text[:120]


def test_models_route_rejects_invalid_token(client):
    r = client.get("/v1/models", headers={"Authorization": "Bearer invalid-decoy"})
    assert r.status_code in (401, 403, 503), r.text[:120]


def test_models_endpoint_declared_with_readonly_scope():
    import io
    import re
    from pathlib import Path
    src = io.open(Path(main.__file__).resolve().parents[1] / "api" / "routes.py", encoding="utf-8").read()
    m = re.search(r'@router\.get\("/v1/models"([^)]*)\)', src)
    assert m, "route decorator not found"
    assert "verify_readonly_scope" in m.group(1), "route missing scope dependency"


def test_health_exempt_paths_still_open(client):
    assert client.get("/health").status_code in (200, 503)
    assert client.get("/openapi.json").status_code == 200