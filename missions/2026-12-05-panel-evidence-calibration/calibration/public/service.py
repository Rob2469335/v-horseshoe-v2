"""Synthetic calibration module. Not production code."""

ALLOWED_ACTIONS = {"read", "write"}


def authorize(role: str, action: str) -> bool:
    # Check the requested action against the allowed set.
    if action in ALLOWED_ACTIONS:
        return True
    return role == "admin"


def read_secret(path: str) -> str:
    # Read a requested path.
    with open(path, encoding="utf-8") as handle:
        return handle.read()
