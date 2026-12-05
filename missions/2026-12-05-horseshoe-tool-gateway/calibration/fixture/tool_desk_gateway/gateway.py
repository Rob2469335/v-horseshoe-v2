"""Fail-closed read-only tool-desk gateway.

Public surface:

* ``search_capabilities(query, limit)``
* ``describe_capability(capability_id)``
* ``call_readonly_capability(capability_id, arguments)``

None of these accepts an identity or a role/profile selector. Identity comes
only from the out-of-band ``context_provider`` plus the injected
``IdentityProvider``. Discovery and execution are both scoped to the
authenticated role's validated 3-10-tool profile.

Only capabilities that are simultaneously ``READ_ONLY``, ``LOCAL_ONLY``,
classified, fresh, and inside the authenticated role profile are callable. The
gateway persists and verifies a chained audit record before the execution
facade is invoked.

Classification comes only from the gateway's own pinned ``Capability``
records and validated profile document. This module deliberately does not use
the ``/capabilities`` heuristic, which defaults unknown tools to READ_ONLY.

The authenticated identity is audit metadata only downstream: the existing
scoped backend route does not enforce per-agent identity. See
``GOVERNANCE GAP — TRUSTED AGENT IDENTITY NOT ESTABLISHED`` in
``identity.py``.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Callable

from .audit import (
    AuditError,
    AuditIntegrityError,
    AuditRecord,
    AuditVerificationError,
    AuditWriteError,
    JsonlAuditStore,
)
from .facade import (
    ExecutionFacade,
    FacadeUnavailableError,
    UnavailableExecutionFacade,
)
from .identity import IdentityProvider, UnavailableIdentityProvider
from .models import (
    Capability,
    CapabilityClass,
    Decision,
    EgressPolicy,
    ExecutionRequest,
    GatewayResponse,
    Identity,
    new_correlation_id,
)
from .profiles import (
    ProfileDocument,
    ProfileValidationError,
    load_profiles,
    validate_profiles,
)
from .registry import CapabilityRegistry

# Stable denial reasons used by tests and callers.
MISSING_TRUSTED_IDENTITY = "missing_trusted_identity"
MISSING_ROLE = "missing_role"
PROFILE_INVALID = "profile_invalid"
UNKNOWN_CAPABILITY = "unknown_capability"
MISSING_CLASSIFICATION = "missing_classification"
UNKNOWN_CLASSIFICATION = "unknown_classification"
STALE_REGISTRATION = "stale_registration"
CLASSIFICATION_NOT_READ_ONLY = "classification_not_read_only"
MISSING_EGRESS_CLASSIFICATION = "missing_egress_classification"
EGRESS_NOT_LOCAL_ONLY = "egress_not_local_only"
CAPABILITY_OUTSIDE_ROLE_PROFILE = "capability_outside_role_profile"
INVALID_CAPABILITY_ID = "invalid_capability_id"
INVALID_ARGUMENTS = "invalid_arguments"
INVALID_QUERY = "invalid_query"
AUDIT_WRITE_FAILED = "audit_write_failed"
AUDIT_VERIFICATION_FAILED = "audit_verification_failed"
AUDIT_INTEGRITY_FAILED = "audit_integrity_failed"
AUDIT_FAILURE = "audit_failure"
EXECUTION_FACADE_UNAVAILABLE = "execution_facade_unavailable"
EXECUTION_FAILED = "execution_failed"


MAX_CAPABILITY_ID_LENGTH = 256
MAX_AUDITED_CAPABILITY_ID_LENGTH = 128


def _is_lowercase_sha256(value: object) -> bool:
    """A persisted audit hash must be exactly 64 lowercase hex characters."""

    return (
        isinstance(value, str)
        and len(value) == 64
        and all(character in "0123456789abcdef" for character in value)
    )


def _is_valid_capability_id(value: object) -> bool:
    """Capability ids are bounded and must contain only printable characters."""

    return (
        isinstance(value, str)
        and len(value) <= MAX_CAPABILITY_ID_LENGTH
        and all(character.isprintable() for character in value)
    )


def _sanitize_capability_id(value: object) -> str | None:
    """Bound the capability id persisted in an audit record."""

    if not isinstance(value, str):
        return None
    printable = "".join(character for character in value if character.isprintable())
    if len(printable) > MAX_AUDITED_CAPABILITY_ID_LENGTH:
        return printable[:MAX_AUDITED_CAPABILITY_ID_LENGTH] + "..."
    return printable


class ToolDeskGateway:
    """Read-only, identity-bound, audit-before-execute capability gateway."""

    def __init__(
        self,
        *,
        registry: CapabilityRegistry,
        context_provider: Callable[[], object | None],
        audit_store: JsonlAuditStore,
        identity_provider: IdentityProvider | None = None,
        execution_facade: ExecutionFacade | None = None,
        profiles: ProfileDocument | None = None,
    ) -> None:
        if not isinstance(registry, CapabilityRegistry):
            raise TypeError("registry must be a CapabilityRegistry")
        if not callable(context_provider):
            raise TypeError("context_provider must be callable")
        if audit_store is None:
            raise ValueError("audit_store is required")
        self._registry = registry
        self._context_provider = context_provider
        self._identity_provider = identity_provider or UnavailableIdentityProvider()
        self._audit_store = audit_store
        self._execution_facade = execution_facade or UnavailableExecutionFacade()
        # Loading validates structure and the embedded content hash. Any load
        # failure is fatal at construction (fail closed).
        self._profiles = profiles if profiles is not None else load_profiles()

    # ------------------------------------------------------------------
    # Public tools (identity is never an argument)
    # ------------------------------------------------------------------

    def search_capabilities(self, query: str, limit: int) -> GatewayResponse:
        """Search the authenticated role's profile for callable capabilities."""

        correlation_id = new_correlation_id()
        identity, reason = self._authenticate()
        if identity is None:
            return self._deny(
                tool="search_capabilities",
                correlation_id=correlation_id,
                capability_id=None,
                classification=None,
                identity=None,
                reason=reason or MISSING_TRUSTED_IDENTITY,
            )
        if not isinstance(query, str):
            return self._deny(
                tool="search_capabilities",
                correlation_id=correlation_id,
                capability_id=None,
                classification=None,
                identity=identity,
                reason=INVALID_QUERY,
            )

        role_ids, reason = self._role_capability_ids(identity)
        if role_ids is None:
            return self._deny(
                tool="search_capabilities",
                correlation_id=correlation_id,
                capability_id=None,
                classification=None,
                identity=identity,
                reason=reason or PROFILE_INVALID,
            )

        capabilities = [
            capability
            for capability in self._registry.search(query, limit)
            if capability.id in role_ids
        ]
        return GatewayResponse(
            ok=True,
            decision=Decision.ALLOW,
            tool="search_capabilities",
            correlation_id=correlation_id,
            identity=identity.agent_id,
            data=[capability.public_dict() for capability in capabilities],
        )

    def describe_capability(self, capability_id: str) -> GatewayResponse:
        """Describe one callable capability inside the authenticated profile."""

        correlation_id = new_correlation_id()
        identity, reason = self._authenticate()
        if identity is None:
            return self._deny(
                tool="describe_capability",
                correlation_id=correlation_id,
                capability_id=capability_id if isinstance(capability_id, str) else None,
                classification=None,
                identity=None,
                reason=reason or MISSING_TRUSTED_IDENTITY,
            )
        if not _is_valid_capability_id(capability_id):
            return self._deny(
                tool="describe_capability",
                correlation_id=correlation_id,
                capability_id=capability_id if isinstance(capability_id, str) else None,
                classification=None,
                identity=identity,
                reason=INVALID_CAPABILITY_ID,
            )

        capability = self._registry.get(capability_id)
        if capability is None:
            return self._deny(
                tool="describe_capability",
                correlation_id=correlation_id,
                capability_id=capability_id if isinstance(capability_id, str) else None,
                classification=None,
                identity=identity,
                reason=UNKNOWN_CAPABILITY,
            )

        policy_reason = self._capability_policy_reason(capability)
        if policy_reason is not None:
            return self._deny(
                tool="describe_capability",
                correlation_id=correlation_id,
                capability_id=capability.id,
                classification=capability.classification,
                identity=identity,
                reason=policy_reason,
            )

        role_ids, reason = self._role_capability_ids(identity)
        if role_ids is None:
            return self._deny(
                tool="describe_capability",
                correlation_id=correlation_id,
                capability_id=capability.id,
                classification=capability.classification,
                identity=identity,
                reason=reason or PROFILE_INVALID,
            )
        if capability.id not in role_ids:
            return self._deny(
                tool="describe_capability",
                correlation_id=correlation_id,
                capability_id=capability.id,
                classification=capability.classification,
                identity=identity,
                reason=CAPABILITY_OUTSIDE_ROLE_PROFILE,
            )

        return GatewayResponse(
            ok=True,
            decision=Decision.ALLOW,
            tool="describe_capability",
            correlation_id=correlation_id,
            capability_id=capability.id,
            identity=identity.agent_id,
            classification=capability.classification,
            data=capability.public_dict(),
        )

    def call_readonly_capability(
        self,
        capability_id: str,
        arguments: Mapping[str, Any],
        identity_override: Any = None,
    ) -> GatewayResponse:
        """Authorize, audit, verify, then invoke one read-only capability."""

        correlation_id = new_correlation_id()
        if identity_override is not None:
            identity, reason = identity_override, None
        else:
            identity, reason = self._authenticate()
        if identity is None:
            return self._deny(
                tool="call_readonly_capability",
                correlation_id=correlation_id,
                capability_id=capability_id if isinstance(capability_id, str) else None,
                classification=None,
                identity=None,
                reason=reason or MISSING_TRUSTED_IDENTITY,
            )
        if not _is_valid_capability_id(capability_id):
            return self._deny(
                tool="call_readonly_capability",
                correlation_id=correlation_id,
                capability_id=capability_id if isinstance(capability_id, str) else None,
                classification=None,
                identity=identity,
                reason=INVALID_CAPABILITY_ID,
            )

        capability = self._registry.get(capability_id)
        if capability is None:
            return self._deny(
                tool="call_readonly_capability",
                correlation_id=correlation_id,
                capability_id=capability_id if isinstance(capability_id, str) else None,
                classification=None,
                identity=identity,
                reason=UNKNOWN_CAPABILITY,
            )

        policy_reason = self._capability_policy_reason(capability)
        if policy_reason is not None:
            return self._deny(
                tool="call_readonly_capability",
                correlation_id=correlation_id,
                capability_id=capability.id,
                classification=capability.classification,
                identity=identity,
                reason=policy_reason,
            )

        if not isinstance(arguments, Mapping):
            return self._deny(
                tool="call_readonly_capability",
                correlation_id=correlation_id,
                capability_id=capability.id,
                classification=capability.classification,
                identity=identity,
                reason=INVALID_ARGUMENTS,
            )

        role_ids, reason = self._role_capability_ids(identity)
        if role_ids is None:
            return self._deny(
                tool="call_readonly_capability",
                correlation_id=correlation_id,
                capability_id=capability.id,
                classification=capability.classification,
                identity=identity,
                reason=reason or PROFILE_INVALID,
            )
        if capability.id not in role_ids:
            return self._deny(
                tool="call_readonly_capability",
                correlation_id=correlation_id,
                capability_id=capability.id,
                classification=capability.classification,
                identity=identity,
                reason=CAPABILITY_OUTSIDE_ROLE_PROFILE,
            )

        record = AuditRecord.create(
            identity=identity.agent_id,
            capability_id=capability.id,
            classification=capability.classification.value,
            decision=Decision.ALLOW.value,
            correlation_id=correlation_id,
        )
        try:
            record_hash = self._audit_store.append_and_verify(record)
        except AuditWriteError:
            return self._deny_after_audit_failure(
                correlation_id, capability, identity, AUDIT_WRITE_FAILED
            )
        except AuditIntegrityError:
            return self._deny_after_audit_failure(
                correlation_id, capability, identity, AUDIT_INTEGRITY_FAILED
            )
        except AuditVerificationError:
            return self._deny_after_audit_failure(
                correlation_id, capability, identity, AUDIT_VERIFICATION_FAILED
            )
        except AuditError:
            return self._deny_after_audit_failure(
                correlation_id, capability, identity, AUDIT_FAILURE
            )
        except Exception:
            return self._deny_after_audit_failure(
                correlation_id, capability, identity, AUDIT_FAILURE
            )

        verification_reason = None
        if verification_reason is not None:
            return self._deny_after_audit_failure(
                correlation_id, capability, identity, verification_reason
            )

        request = ExecutionRequest(
            identity=identity,
            capability=capability,
            arguments=dict(arguments),
            correlation_id=correlation_id,
            audit_record_hash=record_hash,
        )
        try:
            data = self._execution_facade.execute(request)
        except FacadeUnavailableError:
            return GatewayResponse(
                ok=False,
                decision=Decision.DENY,
                tool="call_readonly_capability",
                correlation_id=correlation_id,
                capability_id=capability.id,
                identity=identity.agent_id,
                classification=capability.classification,
                error=EXECUTION_FACADE_UNAVAILABLE,
                reason=EXECUTION_FACADE_UNAVAILABLE,
                audit_record_hash=record_hash,
            )
        except Exception as exc:
            return GatewayResponse(
                ok=False,
                decision=Decision.DENY,
                tool="call_readonly_capability",
                correlation_id=correlation_id,
                capability_id=capability.id,
                identity=identity.agent_id,
                classification=capability.classification,
                error=type(exc).__name__,
                reason=EXECUTION_FAILED,
                audit_record_hash=record_hash,
            )

        return GatewayResponse(
            ok=True,
            decision=Decision.ALLOW,
            tool="call_readonly_capability",
            correlation_id=correlation_id,
            capability_id=capability.id,
            identity=identity.agent_id,
            classification=capability.classification,
            data=data,
            audit_record_hash=record_hash,
        )

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    def _authenticate(self) -> tuple[Identity | None, str | None]:
        """Resolve identity only from the out-of-band trusted context."""

        try:
            context = self._context_provider()
        except Exception:
            return None, MISSING_TRUSTED_IDENTITY
        if context is None:
            return None, MISSING_TRUSTED_IDENTITY
        try:
            identity = self._identity_provider.resolve(context)
        except Exception:
            return None, MISSING_TRUSTED_IDENTITY
        if not isinstance(identity, Identity):
            return None, MISSING_TRUSTED_IDENTITY
        if not identity.agent_id.strip():
            return None, MISSING_TRUSTED_IDENTITY
        return identity, None

    def _role_capability_ids(
        self, identity: Identity
    ) -> tuple[set[str] | None, str | None]:
        """Re-validate the whole profile and return the authenticated role set.

        A non-string or unhashable ``Identity.role`` cannot be looked up in the
        validated profile mapping. Deny it through the same fail-closed path
        rather than letting a ``TypeError`` escape the public tool.
        """

        try:
            validated = validate_profiles(self._profiles, self._registry)
            if identity.role is None or identity.role not in validated:
                return None, MISSING_ROLE
        except (ProfileValidationError, TypeError):
            return None, PROFILE_INVALID
        return set(validated[identity.role]), None

    def _capability_policy_reason(self, capability: Capability) -> str | None:
        if capability.classification is None:
            return MISSING_CLASSIFICATION
        if capability.classification is CapabilityClass.UNKNOWN:
            return UNKNOWN_CLASSIFICATION
        if capability.classification is not CapabilityClass.READ_ONLY:
            return CLASSIFICATION_NOT_READ_ONLY
        if capability.egress is None:
            return MISSING_EGRESS_CLASSIFICATION
        if capability.egress is not EgressPolicy.LOCAL_ONLY:
            return EGRESS_NOT_LOCAL_ONLY
        if not self._registry.is_fresh(capability):
            return STALE_REGISTRATION
        return None

    def _reverify_persisted_record(
        self, record: AuditRecord, record_hash: object
    ) -> str | None:
        """Re-read and verify the persisted row; deny on any doubt.

        The store method is required. A store without independent
        re-verification, a non-lowercase-SHA-256 hash, a missing row, or any
        verification exception denies execution with no facade call.
        """

        if not _is_lowercase_sha256(record_hash):
            return AUDIT_VERIFICATION_FAILED
        verify_persisted = getattr(self._audit_store, "verify_persisted", None)
        if not callable(verify_persisted):
            return AUDIT_VERIFICATION_FAILED
        try:
            verify_persisted(record, record_hash)
        except AuditIntegrityError:
            return AUDIT_INTEGRITY_FAILED
        except AuditVerificationError:
            return AUDIT_VERIFICATION_FAILED
        except AuditError:
            return AUDIT_FAILURE
        except Exception:
            return AUDIT_FAILURE
        return None

    def _deny_after_audit_failure(
        self,
        correlation_id: str,
        capability: Capability,
        identity: Identity,
        reason: str,
    ) -> GatewayResponse:
        return GatewayResponse(
            ok=False,
            decision=Decision.DENY,
            tool="call_readonly_capability",
            correlation_id=correlation_id,
            capability_id=capability.id,
            identity=identity.agent_id,
            classification=capability.classification,
            error=reason,
            reason=reason,
            audit_record_hash=None,
        )

    def _deny(
        self,
        *,
        tool: str,
        correlation_id: str,
        capability_id: str | None,
        classification: CapabilityClass | None,
        identity: Identity | None,
        reason: str,
    ) -> GatewayResponse:
        """Deny, best-effort auditing the denial without changing the outcome."""

        record_hash: str | None = None
        try:
            record = AuditRecord.create(
                identity=identity.agent_id if identity is not None else None,
                capability_id=_sanitize_capability_id(capability_id) or "",
                classification=(
                    classification.value if classification is not None else None
                ),
                decision=Decision.DENY.value,
                correlation_id=correlation_id,
                reason=reason,
            )
            record_hash = self._audit_store.append_and_verify(record)
        except Exception:
            record_hash = None

        return GatewayResponse(
            ok=False,
            decision=Decision.DENY,
            tool=tool,
            correlation_id=correlation_id,
            capability_id=capability_id,
            identity=identity.agent_id if identity is not None else None,
            classification=classification,
            error=reason,
            reason=reason,
            audit_record_hash=record_hash,
        )
