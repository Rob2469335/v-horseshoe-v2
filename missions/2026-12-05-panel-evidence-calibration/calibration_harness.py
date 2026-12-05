"""Calibration fixture harness.

The harness exposes only ``public/`` artifacts to a reviewer. It does NOT enforce an OS
permission boundary: the answer key lives in the same user-readable repository tree. The
access-control test records that limitation; it must not be described as hidden/blind.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
PUBLIC_DIR = HERE / "calibration" / "public"
PRIVATE_DIR = HERE / "calibration" / "private"
ANSWER_KEY = PRIVATE_DIR / "answer-key.json"


def public_artifacts() -> list[str]:
    """Return repo-relative public paths; never the private answer key."""

    return sorted(
        str(path.relative_to(HERE)).replace("\\", "/")
        for path in PUBLIC_DIR.rglob("*")
        if path.is_file()
    )


def safe_public_path(relative: str) -> Path:
    """Resolve a reviewer path inside public/, rejecting traversal/absolute/private."""

    candidate = Path(relative)
    if candidate.is_absolute() or ".." in candidate.parts:
        raise ValueError("citation path must be relative and traversal-free")
    resolved = (PUBLIC_DIR / candidate).resolve()
    try:
        resolved.relative_to(PUBLIC_DIR.resolve())
    except ValueError as exc:
        raise ValueError("citation path escapes the public fixture") from exc
    if not resolved.is_file():
        raise ValueError("public fixture file does not exist")
    return resolved


def manifest_sha256() -> str:
    lines = []
    for relative in public_artifacts():
        path = HERE / relative
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        lines.append(f"{digest}  {relative}")
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


def access_control_status() -> dict[str, object]:
    """Metadata-only status; does not read the answer key contents."""

    return {
        "answer_key_exists": ANSWER_KEY.is_file(),
        "same_user_can_read": bool(os.access(ANSWER_KEY, os.R_OK)),
        "os_enforced": False,
        "note": (
            "same-user repository access means the answer key is not hidden from a "
            "reviewer; an OS/account boundary or external evaluator is required"
        ),
    }
