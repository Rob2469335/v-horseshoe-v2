"""Capability registration with a fail-closed TTL.

``search`` returns only capabilities that satisfy both policy axes and are
still fresh. The gateway re-checks the same axes before execution; search is a
discovery convenience, never an authorization decision.
"""

from __future__ import annotations

import time
from dataclasses import replace
from typing import Callable, Iterable

from .models import Capability, CapabilityClass, EgressPolicy


class CapabilityRegistry:
    """In-memory capability registry with a deterministic freshness clock."""

    def __init__(
        self,
        *,
        ttl_seconds: float = 300.0,
        clock: Callable[[], float] = time.time,
    ) -> None:
        if ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be positive")
        self._ttl_seconds = float(ttl_seconds)
        self._clock = clock
        self._capabilities: dict[str, Capability] = {}

    def register(self, capability: Capability) -> None:
        """Register or replace a capability, stamping its registration time."""

        if not isinstance(capability, Capability):
            raise TypeError("capability must be a Capability")
        if not capability.id:
            raise ValueError("capability id must not be empty")
        if capability.registered_at is None:
            capability = replace(capability, registered_at=self._clock())
        self._capabilities[capability.id] = capability

    def unregister(self, capability_id: str) -> None:
        """Remove a capability. Used by tests and by registry refreshes."""

        self._capabilities.pop(capability_id, None)

    def get(self, capability_id: str) -> Capability | None:
        if not isinstance(capability_id, str):
            return None
        return self._capabilities.get(capability_id)

    def all(self) -> Iterable[Capability]:
        return tuple(self._capabilities.values())

    def is_fresh(self, capability: Capability, *, at: float | None = None) -> bool:
        """A registration is fresh only inside the configured TTL."""

        if capability.registered_at is None:
            return False
        now = self._clock() if at is None else at
        return (now - capability.registered_at) <= self._ttl_seconds

    def is_locally_classified(self, capability: Capability) -> bool:
        """Both axes must be explicitly present and permissive."""

        return (
            capability.classification is CapabilityClass.READ_ONLY
            and capability.egress is EgressPolicy.LOCAL_ONLY
        )

    def search(self, query: str, limit: int = 50) -> list[Capability]:
        """Search only callable-shaped capabilities (read-only, local, fresh).

        This does not know about role profiles; the gateway intersects the
        result with the authenticated role's validated profile.
        """

        try:
            limit_int = int(limit)
        except (TypeError, ValueError):
            limit_int = 50
        limit_int = max(1, min(limit_int, 50))
        needle = query.strip().lower() if isinstance(query, str) else ""

        scored: list[tuple[int, str, Capability]] = []
        for capability in self._capabilities.values():
            if not self.is_locally_classified(capability):
                continue
            if not self.is_fresh(capability):
                continue
            haystack = (
                f"{capability.id} {capability.name} "
                f"{capability.description} {' '.join(capability.tags)}"
            ).lower()
            if needle and needle not in haystack:
                continue
            exact = capability.id.lower() == needle or capability.name.lower() == needle
            score = 2 if exact else 1
            scored.append((score, capability.id, capability))

        scored.sort(key=lambda item: (-item[0], item[1]))
        return [capability for _, _, capability in scored[:limit_int]]
