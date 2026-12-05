"""Trusted execution identity for the tool-desk gateway.

Identity never comes from a model-supplied tool argument, a caller label, or an
environment variable the model can control. The gateway receives an opaque
execution context out of band (``context_provider``) and asks an injected
``IdentityProvider`` to resolve it.

The production default is ``UnavailableIdentityProvider``, which always returns
``None`` and therefore denies every call and discovery request. Wiring a real
provider requires an independently established trusted identity source.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from .models import Identity

GOVERNANCE_GAP = "GOVERNANCE GAP — TRUSTED AGENT IDENTITY NOT ESTABLISHED"


@runtime_checkable
class IdentityProvider(Protocol):
    """Resolve an out-of-band execution context into an authenticated identity."""

    def resolve(self, context: object | None) -> Identity | None:
        """Return the authenticated identity, or ``None`` to deny."""


class UnavailableIdentityProvider:
    """Production default: no trusted identity source exists yet.

    Returning ``None`` is intentional. Do not replace this with environment
    values, caller labels, or model-supplied identity.
    """

    def resolve(self, context: object | None) -> Identity | None:
        return None
