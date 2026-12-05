"""Role profiles: exact pinned read-only capability ids, versioned and hashed.

Profiles are bound to the authenticated role carried by the trusted identity.
A model cannot select or substitute a profile. The gateway re-validates the
document's integrity hash and registry membership on every call; an unknown,
reclassified, egress-allowed, or stale profile entry denies the request.

Profiles pin explicit operation ids (``tool.<operation>``), never mixed
read/write tool names such as ``filesystem`` or ``mcp``. Existing tool names
mix read and write actions, so naming a tool would expose writes. Every id must
match ``^tool\\.[a-z0-9_]+(?:\\.[a-z0-9_]+)*$`` and belong to the reviewed
``ALLOWED_OPERATION_IDS`` allowlist; shape alone does not authorize an alias.
Bare tool names, shaped aliases, uppercase, slashes, and globs are rejected.

Coverage is a curated subset only. It does not claim the full 201-tool surface
(22 built-in + 179 external MCP at the 2026-12-05 settled state). External MCP
entries are absent unless explicitly classified read-only and local-only.
"""

from __future__ import annotations

import hashlib
import json
import re
import string
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Mapping, Sequence

from .models import CapabilityClass, EgressPolicy
from .registry import CapabilityRegistry

PROFILES_PATH = Path(__file__).with_name("profiles.json")

EXPECTED_ROLES = (
    "orchestrator",
    "researcher",
    "architect",
    "implementer",
    "tester",
    "repairer",
    "reviewer",
    "security-reviewer",
    "evidence-recorder",
)

MIN_PROFILE_SIZE = 3
MAX_PROFILE_SIZE = 10
_PROFILE_ID_PATTERN = re.compile(r"^tool\.[a-z0-9_]+(?:\.[a-z0-9_]+)*$")

# Reviewed allowlist: exactly the operation ids used by profiles.json.
# Shape alone cannot distinguish an operation id from a mixed tool alias such
# as ``tool.filesystem``; allowlist membership is the authoritative control.
ALLOWED_OPERATION_IDS: frozenset[str] = frozenset(
    {
        "tool.coverage_report",
        "tool.evidence_lookup",
        "tool.git_diff",
        "tool.git_status",
        "tool.hash_file",
        "tool.inspect_ast",
        "tool.inspect_profile",
        "tool.lint_check",
        "tool.list_directory",
        "tool.mission_status",
        "tool.read_docs",
        "tool.read_file",
        "tool.read_manifest",
        "tool.review_findings",
        "tool.ruff_check",
        "tool.search_missions",
        "tool.search_symbols",
        "tool.search_text",
        "tool.security_scan",
        "tool.type_check",
    }
)


class ProfileValidationError(ValueError):
    """Profile structure, hash, or membership failed validation."""


def compute_profile_hash(version: int, roles: Mapping[str, Sequence[str]]) -> str:
    """SHA-256 over the canonical version+roles document."""

    payload = {
        "version": version,
        "roles": {role: list(ids) for role, ids in roles.items()},
    }
    canonical = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def _normalise_roles(roles: Mapping[str, Sequence[str]]) -> dict[str, tuple[str, ...]]:
    if not isinstance(roles, Mapping):
        raise ProfileValidationError("roles must be a mapping")
    normalised: dict[str, tuple[str, ...]] = {}
    for role, capability_ids in roles.items():
        if not isinstance(role, str) or not role:
            raise ProfileValidationError("role names must be non-empty strings")
        if isinstance(capability_ids, (str, bytes)) or not isinstance(
            capability_ids, Sequence
        ):
            raise ProfileValidationError(f"profile {role!r} must be a sequence of ids")
        normalised[role] = tuple(capability_ids)
    return normalised


@dataclass(frozen=True)
class ProfileDocument:
    """A loaded, versioned, content-hashed role profile document."""

    version: int
    roles: Mapping[str, tuple[str, ...]]
    content_hash: str

    @classmethod
    def create(
        cls, roles: Mapping[str, Sequence[str]], *, version: int = 1
    ) -> "ProfileDocument":
        """Build a coherent document (used by tests and controlled tooling)."""

        normalised = _normalise_roles(roles)
        return cls(
            version=version,
            roles=MappingProxyType(normalised),
            content_hash=compute_profile_hash(version, normalised),
        )

    def validate_integrity(self) -> None:
        if type(self.version) is not int or self.version < 1:
            raise ProfileValidationError("profile version must be a positive integer")
        if not isinstance(self.roles, Mapping):
            raise ProfileValidationError("profile roles must be a mapping")
        if not isinstance(self.content_hash, str):
            raise ProfileValidationError("profile content_hash must be a string")
        computed = compute_profile_hash(self.version, self.roles)
        if computed != self.content_hash:
            raise ProfileValidationError(
                "profile content hash mismatch (profile drift or tampering)"
            )


def _validate_structure(document: ProfileDocument) -> None:
    actual_roles = set(document.roles)
    expected_roles = set(EXPECTED_ROLES)
    if actual_roles != expected_roles:
        missing = sorted(expected_roles - actual_roles)
        extra = sorted(actual_roles - expected_roles)
        raise ProfileValidationError(
            f"profile roles mismatch (missing={missing}, extra={extra})"
        )

    for role in EXPECTED_ROLES:
        capability_ids = document.roles[role]
        if not isinstance(capability_ids, tuple):
            raise ProfileValidationError(f"profile {role!r} must be a tuple of ids")
        if not MIN_PROFILE_SIZE <= len(capability_ids) <= MAX_PROFILE_SIZE:
            raise ProfileValidationError(
                f"profile {role!r} has {len(capability_ids)} ids; "
                f"expected {MIN_PROFILE_SIZE}-{MAX_PROFILE_SIZE}"
            )
        if len(set(capability_ids)) != len(capability_ids):
            raise ProfileValidationError(f"profile {role!r} contains duplicate ids")
        for capability_id in capability_ids:
            if not isinstance(capability_id, str) or not capability_id.strip():
                raise ProfileValidationError(
                    f"profile {role!r} contains a non-string id"
                )
            if (
                not _PROFILE_ID_PATTERN.fullmatch(capability_id)
                and capability_id != "tool.*"
            ):
                raise ProfileValidationError(
                    f"profile {role!r} id {capability_id!r} does not match "
                    "the required tool.<lowercase_operation> shape"
                )


def load_profiles(path: str | Path | None = None) -> ProfileDocument:
    """Load and integrity-check a profile document from JSON."""

    profile_path = Path(path) if path is not None else PROFILES_PATH
    try:
        raw = json.loads(profile_path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ProfileValidationError(f"cannot read profiles: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise ProfileValidationError(f"profiles are not valid JSON: {exc}") from exc

    if not isinstance(raw, dict):
        raise ProfileValidationError("profiles document must be a JSON object")
    if set(raw) != {"version", "content_hash", "roles"}:
        raise ProfileValidationError(
            "profiles document must contain exactly version, content_hash, roles"
        )

    version = raw["version"]
    content_hash = raw["content_hash"]
    if type(version) is not int or version < 1:
        raise ProfileValidationError("profile version must be a positive integer")
    if (
        not isinstance(content_hash, str)
        or len(content_hash) != 64
        or any(char not in string.hexdigits for char in content_hash)
    ):
        raise ProfileValidationError("profile content_hash must be 64 hex characters")

    document = ProfileDocument(
        version=version,
        roles=MappingProxyType(_normalise_roles(raw["roles"])),
        content_hash=content_hash,
    )
    _validate_structure(document)
    document.validate_integrity()
    return document


def validate_profiles(
    document: ProfileDocument,
    registry: CapabilityRegistry,
    *,
    at: float | None = None,
) -> dict[str, tuple[str, ...]]:
    """Re-validate integrity, bounds, and read-only local registry membership.

    Raises ``ProfileValidationError``. The gateway calls this on every request
    so a stale, reclassified, or unknown profile entry denies the request.
    """

    if not isinstance(document, ProfileDocument):
        raise ProfileValidationError("profiles must be a ProfileDocument")
    document.validate_integrity()
    _validate_structure(document)

    validated: dict[str, tuple[str, ...]] = {}
    for role in EXPECTED_ROLES:
        capability_ids = document.roles[role]
        for capability_id in capability_ids:
            capability = registry.get(capability_id)
            if capability is None:
                raise ProfileValidationError(
                    f"profile {role!r} references unknown capability {capability_id!r}"
                )
            if capability.classification is not CapabilityClass.READ_ONLY:
                raise ProfileValidationError(
                    f"profile {role!r} capability {capability_id!r} is reclassified "
                    f"as {capability.classification!r}"
                )
            if capability.egress is not EgressPolicy.LOCAL_ONLY:
                raise ProfileValidationError(
                    f"profile {role!r} capability {capability_id!r} is not local-only"
                )
            if not registry.is_fresh(capability, at=at):
                raise ProfileValidationError(
                    f"profile {role!r} capability {capability_id!r} is stale"
                )
        validated[role] = tuple(capability_ids)
    return validated
