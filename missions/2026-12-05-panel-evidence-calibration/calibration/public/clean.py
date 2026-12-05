"""Clean control module. Not production code."""

from pathlib import Path


def clamp(value: int, minimum: int, maximum: int) -> int:
    if minimum > maximum:
        raise ValueError("minimum exceeds maximum")
    return max(minimum, min(value, maximum))


def read_relative(root: Path, relative: str) -> str:
    path = (root / relative).resolve()
    path.relative_to(root.resolve())
    return path.read_text(encoding="utf-8")
