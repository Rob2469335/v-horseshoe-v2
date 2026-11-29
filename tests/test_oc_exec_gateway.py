"""Offline tests for the hardened OpenCode executor gateway.

Every upstream call goes through an ``httpx.ASGITransport`` mock. There are no
sockets, no DNS and no network: a "forbidden" transport raises if the gateway
tries to contact the upstream on a path that must short-circuit, which is how
these tests prove the refusal happens *before* upstream contact.

Covered: model allowlisting (unknown / missing / "14b"), route and client
refusal, declared and streamed oversize bodies, redirects, upstream failure,
rate limiting, concurrency limiting, and audit records that never contain the
prompt body.
"""

from __future__ import annotations

import asyncio
import json
import time

import httpx
import pytest
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, RedirectResponse

from oc_exec.gateway import create_app

GUEST = "10.20.0.2"
OTHER = "10.20.0.9"
MODEL = "robs4b"


# --------------------------------------------------------------------------
# mocks
# --------------------------------------------------------------------------


def _upstream(record: list[dict]) -> FastAPI:
    up = FastAPI()

    @up.post("/v1/chat/completions")
    async def chat(request: Request):
        body = await request.body()
        record.append(json.loads(body))
        return JSONResponse({"choices": [{"message": {"content": "ok"}}]})

    @up.post("/v1/completions")
    async def completions():
        return JSONResponse({"choices": []})

    @up.get("/v1/models")
    async def models():
        return JSONResponse({"data": [{"id": MODEL}]})

    @up.get("/v1/redirect")
    async def redirect():
        return RedirectResponse("/v1/models", status_code=302)

    return up


class _Forbidden(httpx.AsyncBaseTransport):
    """Fails the test if the gateway reaches the upstream at all."""

    async def handle_async_request(self, request):
        raise AssertionError("gateway contacted upstream when it should not have")


class _Unavailable(httpx.AsyncBaseTransport):
    async def handle_async_request(self, request):
        raise httpx.ConnectError("no route to upstream", request=request)


class _Closable(httpx.AsyncBaseTransport):
    """Wraps a transport and records whether the gateway closed its client."""

    def __init__(self, inner):
        self._inner = inner
        self.closed = asyncio.Event()

    async def handle_async_request(self, request):
        return await self._inner.handle_async_request(request)

    async def aclose(self):
        self.closed.set()
        await self._inner.aclose()


def _app(**overrides):
    seen: list[dict] = []
    upstream = _upstream(seen)
    overrides.setdefault("allowed_clients", (GUEST,))
    overrides.setdefault("allowed_models", (MODEL,))
    overrides.setdefault("upstream_transport", httpx.ASGITransport(app=upstream))
    overrides.setdefault("upstream_base_url", "http://127.0.0.1:8080")
    return create_app(**overrides), seen


def _client(app, ip: str = GUEST) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app, client=(ip, 44444)),
        base_url="http://gw",
    )


# --------------------------------------------------------------------------
# model allowlisting — the host-DoS guard
# --------------------------------------------------------------------------


async def test_allowed_model_forwards_unchanged_body():
    app, seen = _app()
    async with _client(app) as client:
        response = await client.post(
            "/v1/chat/completions", json={"model": MODEL, "messages": []}
        )
    assert response.status_code == 200
    assert response.json()["choices"]
    assert seen[0]["model"] == MODEL


async def test_unknown_model_rejected_before_upstream_contact():
    app, _ = _app(upstream_transport=_Forbidden())
    async with _client(app) as client:
        response = await client.post(
            "/v1/chat/completions", json={"model": "qwen2.5-14b", "messages": []}
        )
    assert response.status_code == 400
    assert "model" in response.json()["detail"].lower()


async def test_14b_model_cannot_reach_router_switch():
    """The router kills/spawns host models on ids containing "14b"."""
    app, _ = _app(upstream_transport=_Forbidden())
    async with _client(app) as client:
        response = await client.post("/v1/chat/completions", json={"model": "14b"})
    assert response.status_code == 400


async def test_missing_model_rejected():
    app, _ = _app(upstream_transport=_Forbidden())
    async with _client(app) as client:
        response = await client.post("/v1/chat/completions", json={"messages": []})
    assert response.status_code == 400
    assert "model" in response.json()["detail"].lower()


async def test_invalid_json_rejected():
    app, _ = _app(upstream_transport=_Forbidden())
    async with _client(app) as client:
        response = await client.post(
            "/v1/chat/completions",
            content=b"{not json",
            headers={"content-type": "application/json"},
        )
    assert response.status_code == 400


# --------------------------------------------------------------------------
# route / client / size
# --------------------------------------------------------------------------


async def test_models_get_does_not_require_a_model():
    app, _ = _app()
    async with _client(app) as client:
        response = await client.get("/v1/models")
    assert response.status_code == 200
    assert response.json()["data"][0]["id"] == MODEL


async def test_unknown_route_refused():
    app, _ = _app(upstream_transport=_Forbidden())
    async with _client(app) as client:
        response = await client.get("/v1/secrets")
    assert response.status_code == 404


async def test_foreign_client_refused():
    app, _ = _app(upstream_transport=_Forbidden())
    async with _client(app, ip=OTHER) as client:
        response = await client.post("/v1/chat/completions", json={"model": MODEL})
    assert response.status_code == 403


async def test_declared_content_length_too_large_is_refused_without_reading():
    app, _ = _app(max_body_bytes=64, upstream_transport=_Forbidden())
    async with _client(app) as client:
        response = await client.post(
            "/v1/chat/completions",
            content=b"x" * 512,
            headers={"content-type": "application/json"},
        )
    assert response.status_code == 413


async def test_chunked_oversize_body_is_refused_without_content_length():
    """A dishonest client omits Content-Length; the stream cap must still stop it."""

    async def chunks():
        for _ in range(4):
            yield b"x" * 64

    app, _ = _app(max_body_bytes=64, upstream_transport=_Forbidden())
    async with _client(app) as client:
        response = await client.post(
            "/v1/chat/completions",
            content=chunks(),
            headers={"content-type": "application/json"},
        )
    assert response.status_code == 413


# --------------------------------------------------------------------------
# upstream behaviour
# --------------------------------------------------------------------------


async def test_upstream_redirect_refused():
    app, _ = _app()
    async with _client(app) as client:
        response = await client.get("/v1/redirect")
    # /v1/redirect is not an allowlisted route, so the gateway answers 404
    # before any upstream call; the redirect guard is exercised through the
    # allowlisted route that returns 302 from the mock.
    assert response.status_code == 404


async def test_upstream_redirect_on_allowed_route_refused():
    up = FastAPI()

    @up.post("/v1/chat/completions")
    async def chat():
        return RedirectResponse("/v1/models", status_code=302)

    app = create_app(
        allowed_clients=(GUEST,),
        allowed_models=(MODEL,),
        upstream_transport=httpx.ASGITransport(app=up),
    )
    async with _client(app) as client:
        response = await client.post("/v1/chat/completions", json={"model": MODEL})
    assert response.status_code == 502


async def test_upstream_unavailable_fails_closed():
    app, _ = _app(upstream_transport=_Unavailable())
    async with _client(app) as client:
        response = await client.post("/v1/chat/completions", json={"model": MODEL})
    assert response.status_code == 503


# --------------------------------------------------------------------------
# limits
# --------------------------------------------------------------------------


async def test_rate_limit_refuses_second_request():
    app, _ = _app(rate_limit_per_min=1)
    async with _client(app) as client:
        first = await client.post("/v1/chat/completions", json={"model": MODEL})
        second = await client.post("/v1/chat/completions", json={"model": MODEL})
    assert first.status_code == 200
    assert second.status_code == 429


async def test_concurrency_limit_refuses_while_one_is_in_flight():
    entered = asyncio.Event()
    release = asyncio.Event()
    up = FastAPI()

    @up.post("/v1/chat/completions")
    async def chat():
        entered.set()
        await release.wait()
        return JSONResponse({"ok": True})

    app = create_app(
        allowed_clients=(GUEST,),
        allowed_models=(MODEL,),
        upstream_transport=httpx.ASGITransport(app=up),
        max_concurrent=1,
    )
    async with _client(app) as one, _client(app) as two:
        first = asyncio.create_task(
            one.post("/v1/chat/completions", json={"model": MODEL})
        )
        await asyncio.wait_for(entered.wait(), timeout=2)
        second = await two.post("/v1/chat/completions", json={"model": MODEL})
        assert second.status_code == 429
        release.set()
        assert (await asyncio.wait_for(first, timeout=2)).status_code == 200


# --------------------------------------------------------------------------
# audit
# --------------------------------------------------------------------------


async def test_audit_records_allowed_and_blocked_without_prompt_content():
    records: list[dict] = []
    app, _ = _app(audit_sink=records.append)
    async with _client(app) as client:
        await client.post(
            "/v1/chat/completions",
            json={"model": MODEL, "messages": [{"role": "user", "content": "SECRET-PROMPT"}]},
        )
        await client.post(
            "/v1/chat/completions", json={"model": "not-allowed", "messages": []}
        )

    assert [r["status"] for r in records] == [200, 400]
    assert records[0]["model"] == MODEL
    assert records[1]["reason"] == "model_not_allowed"
    blob = json.dumps(records)
    assert "SECRET-PROMPT" not in blob
    assert "messages" not in blob
    assert "authorization" not in blob.lower()


async def test_audit_file_is_jsonl(tmp_path):
    path = tmp_path / "audit.jsonl"
    app, _ = _app(audit_path=str(path))
    async with _client(app) as client:
        await client.post("/v1/chat/completions", json={"model": MODEL})
    lines = path.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1
    record = json.loads(lines[0])
    assert record["status"] == 200
    assert "body_sha256_12" in record


async def test_refused_request_never_touches_the_upstream_transport():
    """Belt-and-braces: the forbidden transport would raise on any contact."""
    app, seen = _app(upstream_transport=_Forbidden(), max_body_bytes=8)
    async with _client(app) as client:
        oversized = await client.post(
            "/v1/chat/completions",
            content=b"{}",
            headers={"content-length": "999"},
        )
        # Under the 8-byte cap, so the refusal comes from model validation,
        # not from the size check.
        unknown = await client.post("/v1/chat/completions", content=b"{}")
    assert oversized.status_code == 413
    assert unknown.status_code == 400
    assert seen == []


# --------------------------------------------------------------------------
# timeout, disconnect and cancellation cleanup
# --------------------------------------------------------------------------


async def test_upstream_timeout_returns_504_and_closes_the_client():
    up = FastAPI()

    @up.post("/v1/chat/completions")
    async def slow():
        await asyncio.sleep(5)
        return JSONResponse({"ok": True})

    transport = _Closable(httpx.ASGITransport(app=up))
    app = create_app(
        allowed_clients=(GUEST,),
        allowed_models=(MODEL,),
        upstream_transport=transport,
        request_timeout=0.05,
    )
    started = time.monotonic()
    async with _client(app) as client:
        response = await client.post("/v1/chat/completions", json={"model": MODEL})
    elapsed = time.monotonic() - started

    assert response.status_code == 504
    assert elapsed < 2, f"timeout was not applied (took {elapsed:.2f}s)"
    assert transport.closed.is_set(), "upstream client was not closed on timeout"


async def test_upstream_error_closes_the_client():
    transport = _Closable(_Unavailable())
    app = create_app(
        allowed_clients=(GUEST,),
        allowed_models=(MODEL,),
        upstream_transport=transport,
    )
    async with _client(app) as client:
        response = await client.post("/v1/chat/completions", json={"model": MODEL})

    assert response.status_code == 503
    assert transport.closed.is_set(), "upstream client was not closed on error"


async def test_successful_stream_closes_the_client_when_consumed():
    seen: list[dict] = []
    transport = _Closable(httpx.ASGITransport(app=_upstream(seen)))
    app = create_app(
        allowed_clients=(GUEST,),
        allowed_models=(MODEL,),
        upstream_transport=transport,
    )
    async with _client(app) as client:
        response = await client.post("/v1/chat/completions", json={"model": MODEL})
        await response.aread()

    assert response.status_code == 200
    assert transport.closed.is_set(), "stream cleanup did not close the upstream client"


async def test_cancelled_request_disconnect_closes_the_client():
    """A client disconnect surfaces as task cancellation; the client must still close."""
    entered = asyncio.Event()
    up = FastAPI()

    @up.post("/v1/chat/completions")
    async def slow():
        entered.set()
        await asyncio.sleep(5)
        return JSONResponse({"ok": True})

    transport = _Closable(httpx.ASGITransport(app=up))
    app = create_app(
        allowed_clients=(GUEST,),
        allowed_models=(MODEL,),
        upstream_transport=transport,
        request_timeout=30.0,
    )
    async with _client(app) as client:
        task = asyncio.create_task(
            client.post("/v1/chat/completions", json={"model": MODEL})
        )
        await asyncio.wait_for(entered.wait(), timeout=2)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    assert transport.closed.is_set(), "upstream client leaked after cancellation"


async def test_cancellation_is_audited_without_prompt_content():
    records: list[dict] = []
    entered = asyncio.Event()
    up = FastAPI()

    @up.post("/v1/chat/completions")
    async def slow():
        entered.set()
        await asyncio.sleep(5)
        return JSONResponse({"ok": True})

    app = create_app(
        allowed_clients=(GUEST,),
        allowed_models=(MODEL,),
        upstream_transport=httpx.ASGITransport(app=up),
        request_timeout=30.0,
        audit_sink=records.append,
    )
    async with _client(app) as client:
        task = asyncio.create_task(
            client.post(
                "/v1/chat/completions",
                json={"model": MODEL, "messages": [{"content": "SECRET"}]},
            )
        )
        await asyncio.wait_for(entered.wait(), timeout=2)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    assert records, "cancellation produced no audit record"
    assert records[0]["reason"] == "client_cancelled"
    assert "SECRET" not in json.dumps(records)
