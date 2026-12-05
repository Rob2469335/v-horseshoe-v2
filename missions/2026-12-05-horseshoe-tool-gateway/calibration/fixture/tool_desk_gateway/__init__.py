"""Standalone read-only tool-desk gateway.

Library only: this package does not wire itself into OpenCode, MCP, or the
production API. See ``MISSION.md`` and ``ADDENDUM-01.md`` under
``missions/2026-12-05-horseshoe-tool-gateway/``.
"""

from .audit import (
    AuditError,
    AuditIntegrityError,
    AuditRecord,
    AuditVerificationError,
    AuditWriteError,
    JsonlAuditStore,
    compute_record_hash,
)
from .facade import (
    BackendExecutionFacade,
    ExecutionFacade,
    ExecutionFacadeError,
    FacadeUnavailableError,
    UnavailableExecutionFacade,
)
from .gateway import ToolDeskGateway
from .identity import (
    GOVERNANCE_GAP,
    IdentityProvider,
    UnavailableIdentityProvider,
)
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
    ALLOWED_OPERATION_IDS,
    EXPECTED_ROLES,
    MAX_PROFILE_SIZE,
    MIN_PROFILE_SIZE,
    PROFILES_PATH,
    ProfileDocument,
    ProfileValidationError,
    compute_profile_hash,
    load_profiles,
    validate_profiles,
)
from .registry import CapabilityRegistry

__all__ = [
    "ALLOWED_OPERATION_IDS",
    "AuditError",
    "AuditIntegrityError",
    "AuditRecord",
    "AuditVerificationError",
    "AuditWriteError",
    "BackendExecutionFacade",
    "Capability",
    "CapabilityClass",
    "CapabilityRegistry",
    "Decision",
    "EXPECTED_ROLES",
    "EgressPolicy",
    "ExecutionFacade",
    "ExecutionFacadeError",
    "ExecutionRequest",
    "FacadeUnavailableError",
    "GOVERNANCE_GAP",
    "GatewayResponse",
    "Identity",
    "IdentityProvider",
    "JsonlAuditStore",
    "MAX_PROFILE_SIZE",
    "MIN_PROFILE_SIZE",
    "PROFILES_PATH",
    "ProfileDocument",
    "ProfileValidationError",
    "ToolDeskGateway",
    "UnavailableExecutionFacade",
    "UnavailableIdentityProvider",
    "compute_profile_hash",
    "compute_record_hash",
    "load_profiles",
    "new_correlation_id",
    "validate_profiles",
]
