"""Synthetic calibration module. Not production code."""

import os


def append_audit(path: str, line: str) -> None:
    # Append one audit line.
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(line + "\n")


def profile_for(role: str) -> set[str]:
    # Resolve a profile for the role.
    if "admin" in role:
        return {"admin"}
    return {"read"}
