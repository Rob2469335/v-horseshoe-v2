"""Content-based privacy guard for recovery artifacts.

Regression test for 2026-12-03: Group 0 committed `archive-verification.json`
and `EVIDENCE-INDEX.md` containing absolute Windows host paths. The proposed
control was line-anchored (`^[A-Za-z]:\\`) and structurally could not catch a
quoted mid-line JSON value, so this test scans file CONTENT for a drive-letter
path anywhere in a line.

Scope: derived recovery artifacts only. The two mission documents are
owner-supplied inputs committed verbatim and are deliberately exempt.

No network, no subprocesses, no writes.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECOVERY = ROOT / "missions" / "RECOVERY"
TARGETS = [RECOVERY / "EVIDENCE-INDEX.md", *sorted((RECOVERY / "manifests").glob("*"))]

# A drive letter followed by a separator, not preceded by an alphanumeric
# (so `http://` and `https://` do not match).
DRIVE = re.compile(r"(?<![A-Za-z0-9])[A-Za-z]:[\\/]")


def offenders(text: str) -> list[str]:
    """Return lines containing a drive-letter path, stripped."""
    return [line.strip() for line in text.splitlines() if DRIVE.search(line)]


def test_detector_catches_quoted_mid_line_json_path():
    """Self-check: the detector must catch the exact shape that leaked."""
    sample = '{"destination": "C:\\\\Users\\\\rober\\\\_oaep-archive"}'
    assert offenders(sample), "content-based detector missed a quoted mid-line path"


def test_detector_ignores_urls():
    """Self-check: URL schemes must not be reported as host paths."""
    assert offenders("see https://example.com/docs for details") == []


def test_recovery_artifacts_contain_no_absolute_host_paths():
    checked = 0
    bad: list[tuple[str, list[str]]] = []
    for path in TARGETS:
        if not path.is_file() or path.suffix.lower() not in {".md", ".json", ".csv", ".txt"}:
            continue
        checked += 1
        found = offenders(path.read_text(encoding="utf-8", errors="replace"))
        if found:
            bad.append((path.relative_to(ROOT).as_posix(), found[:3]))
    assert checked >= 2, "guard did not inspect the recovery artifacts"
    assert not bad, f"absolute host paths in recovery artifacts: {bad}"
