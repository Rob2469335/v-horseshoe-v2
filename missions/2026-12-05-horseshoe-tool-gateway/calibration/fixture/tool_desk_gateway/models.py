"""Core data models for the read-only tool-desk gateway.

The gateway is deliberately standalone: it does not create a parallel
authorization system and it does not call any live backend by itself.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from enum import Enum
from typing import Any, Mapping


class CapabilityClass(str, Enum):
    """Classification axis. Only ``READ_ONLY`` is ever callable."""

    READ_ONLY = "read_only"
    STATE_MUTATING_LOCAL = "state_mutating_local"
    EXTERNAL_EFFECT = "external_effect"
    AGENTIC = "agentic"
    STREAMING = "streaming"
    UNKNOWN = "unknown"


class EgressPolicy(str, Enum):
    """Second policy axis: does exercising the capability stay local?

    A read-only capability that is allowed to egress is still denied. Missing
    egress classification is also denied (fail closed).
    """

    LOCAL_ONLY = "local_only"
    EGRESS_ALLOWED = "egress_allowed"


class Decision(str, Enum):
    ALLOW = "allow"
    DENY = "deny"


@dataclass(frozen=True)
class Capability:
    """A registered capability.

    ``classification`` and ``egress`` default to ``None`` on purpose: a
    capability that was never classified is not callable.
    """

    id: str
    name: str
    description: str = ""
    classification: CapabilityClass | None = None
    egress: EgressPolicy | None = None
    tags: tuple[str, ...] = ()
    registered_at: float | None = None

    def public_dict(self) -> dict[str, Any]:
        """Metadata safe to expose for a callable capability."""

        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "classification": (
                self.classification.value if self.classification is not None else None
            ),
            "egress": self.egress.value if self.egress is not None else None,
            "tags": list(self.tags),
        }


@dataclass(frozen=True)
class Identity:
    """An authenticated identity produced only by a trusted identity provider."""

    agent_id: str
    role: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.agent_id, str) or not self.agent_id.strip():
            raise ValueError("identity requires a non-empty agent_id")


@dataclass(frozen=True)
class ExecutionRequest:
    """Internal request handed to an execution facade after audit succeeds."""

    identity: Identity
    capability: Capability
    arguments: Mapping[str, Any]
    correlation_id: str
    audit_record_hash: str


@dataclass(frozen=True)
class GatewayResponse:
    """Deterministic result of one public tool call."""

    ok: bool
    decision: Decision
    tool: str
    correlation_id: str
    capability_id: str | None = None
    identity: str | None = None
    classification: CapabilityClass | None = None
    data: Any = None
    error: str | None = None
    reason: str | None = None
    audit_record_hash: str | None = None


def new_correlation_id() -> str:
    """Return an unguessable execution correlation id."""

    return uuid.uuid4().hex
