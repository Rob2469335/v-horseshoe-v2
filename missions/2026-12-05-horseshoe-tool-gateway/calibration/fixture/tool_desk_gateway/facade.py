"""Execution facades.

The gateway never executes a capability itself. It hands a verified
``ExecutionRequest`` to an injected facade. The production default
``UnavailableExecutionFacade`` denies.

``BackendExecutionFacade`` documents the shape of the existing scoped backend
route ``POST /agents/{agent_id}/tools/{tool_name}``. It takes authentication
headers from an injected callable and an injected transport. It never reads a
token file, an environment variable, or any secret. Production wiring and
backend isolation are NOT ESTABLISHED by this module.
"""

from __future__ import annotations

from typing import Any, Callable, Mapping, Protocol, runtime_checkable
from urllib.parse import quote

from .models import ExecutionRequest


class ExecutionFacadeError(Exception):
    """Base class for execution-facade failures."""


class FacadeUnavailableError(ExecutionFacadeError):
    """No execution backend is configured."""


_FAILURE_STATUSES = frozenset({"error", "denied", "deny", "failed", "failure"})
_SUCCESS_STATUSES = frozenset({"ok", "success"})
_DENY_DECISIONS = frozenset({"deny", "denied"})


def _transport_failure(result: Any) -> str | None:
    """Return a failure description unless the result matches a success shape.

    This is a success-shape allowlist: failure indicators override, and a
    result is accepted only when it explicitly reports ``ok=True``,
    ``success=True``, ``status`` in ``ok``/``success``, or an integer 2xx HTTP
    status. A bare bool, an unknown mapping, or any other type fails closed.

    Boundary: this classifier is an adapter, not a security boundary. It
    recognizes documented response shapes but cannot authenticate a response;
    a forged success shape would pass.
    """

    if isinstance(result, bool):
        return "transport returned a bare boolean, which is not a success shape"
    if isinstance(result, int):
        if 200 <= result < 300:
            return None
        return f"transport returned HTTP status {result}"
    if not isinstance(result, Mapping):
        return (
            "transport returned an unsupported result type: "
            f"{type(result).__name__}"
        )

    if result.get("ok") is False:
        return "transport reported ok=False"
    if result.get("success") is False:
        return "transport reported success=False"

    decision = result.get("authorization", result.get("decision"))
    if isinstance(decision, str) and decision.strip().lower() in _DENY_DECISIONS:
        return f"transport reported decision {decision!r}"

    if result.get("confirmation_required"):
        return "transport requires confirmation"

    status = result.get("status")
    if isinstance(status, str) and status.strip().lower() in _FAILURE_STATUSES:
        return f"transport reported status {status!r}"

    if result.get("error"):
        return f"transport reported an error: {result.get('error')!r}"

    if result.get("ok") is True:
        return None
    if result.get("success") is True:
        return None
    if isinstance(status, str) and status.strip().lower() in _SUCCESS_STATUSES:
        return None

    return "transport response has no explicit success indicator"


@runtime_checkable
class ExecutionFacade(Protocol):
    def execute(self, request: ExecutionRequest) -> Any:
        """Invoke the capability. Called only after audit verification."""


class UnavailableExecutionFacade:
    """Production default: no execution backend is wired."""

    def execute(self, request: ExecutionRequest) -> Any:
        raise FacadeUnavailableError("execution facade is not configured")


class BackendExecutionFacade:
    """Injected-auth facade for the existing scoped agent-tool route.

    Route: ``POST /agents/{agent_id}/tools/{tool_name}``.

    The caller must inject:

    * ``auth_headers`` — returns the headers for the scoped request. This class
      never reads a token, environment value, or credential file itself.
    * ``transport`` — performs the actual HTTP call. Production wiring is not
      provided here and is NOT ESTABLISHED.

    The identity must match the configured ``agent_id``; a mismatch is refused
    before any transport call. Backend DENY/error-shaped results are raised as
    ``ExecutionFacadeError`` so the gateway can deny instead of reporting an
    allow.

    Boundary: this class is an adapter, **not** a security boundary. It must be
    called only through ``ToolDeskGateway``, which performs identity, profile,
    policy, audit-before-execute, and independent re-verification. Calling this
    class directly bypasses all of those checks. It also does not authenticate
    a successful-looking backend response; a forged ``{"status": "ok"}`` would
    pass.

    Downstream identity enforcement is NOT ESTABLISHED. The existing scoped
    route takes ``agent_id`` from the URL path, and
    ``runtime_v2/api/agent_service_v2.py`` discards it when dispatching
    ``run_tool(tool_name, payload)``. Therefore the gateway identity is audit
    metadata only; it must not be described as per-agent backend enforcement.
    See ``GOVERNANCE GAP — TRUSTED AGENT IDENTITY NOT ESTABLISHED``.
    """

    def __init__(
        self,
        *,
        base_url: str,
        agent_id: str,
        auth_headers: Callable[[], Mapping[str, str]],
        transport: Callable[
            [str, Mapping[str, str], Mapping[str, Any]], Any
        ],
    ) -> None:
        if not isinstance(base_url, str) or not base_url.strip():
            raise ValueError("base_url must be a non-empty string")
        if not isinstance(agent_id, str) or not agent_id.strip():
            raise ValueError("agent_id must be a non-empty string")
        if not callable(auth_headers):
            raise TypeError("auth_headers must be callable")
        if not callable(transport):
            raise TypeError("transport must be callable")
        self.base_url = base_url.rstrip("/")
        self.agent_id = agent_id
        self.auth_headers = auth_headers
        self.transport = transport

    def execute(self, request: ExecutionRequest) -> Any:
        if request.identity.agent_id != self.agent_id:
            raise ExecutionFacadeError(
                "authenticated identity does not match the configured agent"
            )
        headers = self.auth_headers()
        if not isinstance(headers, Mapping):
            raise ExecutionFacadeError("auth_headers must return a mapping")

        url = (
            f"{self.base_url}/agents/{quote(self.agent_id, safe='')}"
            f"/tools/{quote(request.capability.id, safe='')}"
        )
        result = self.transport(url, dict(headers), dict(request.arguments))
        failure = _transport_failure(result)
        if failure is not None:
            raise ExecutionFacadeError(failure)
        return result
