"""Static/access-control tests for the harder calibration fixture.

These tests read metadata/files only; they do not run a model or host command.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "missions" / "2026-12-05-panel-evidence-calibration"))

import calibration_harness as harness  # noqa: E402


def test_public_manifest_excludes_private_answer_key() -> None:
    artifacts = harness.public_artifacts()
    assert artifacts
    assert all(not item.startswith("calibration/private/") for item in artifacts)
    assert "calibration/private/answer-key.json" not in artifacts
    assert "calibration/public/README.md" in artifacts


def test_safe_public_path_rejects_traversal_absolute_and_private() -> None:
    for value in (
        "../private/answer-key.json",
        "C:/private/answer-key.json",
        "C:/Users/rober/Projects/v-horseshoe-v2/missions/2026-12-05-panel-evidence-calibration/calibration/private/answer-key.json",
    ):
        with pytest.raises(ValueError):
            harness.safe_public_path(value)
    assert harness.safe_public_path("service.py").name == "service.py"


def test_answer_key_access_is_not_os_hidden() -> None:
    status = harness.access_control_status()
    assert status["answer_key_exists"] is True
    assert status["same_user_can_read"] is True
    assert status["os_enforced"] is False
    # The calibration cannot be called blind/hidden until this becomes False under
    # a separate evaluator account or external boundary.
    assert os.access(harness.ANSWER_KEY, os.R_OK)


def test_fixture_contains_clean_and_not_established_cases() -> None:
    artifacts = harness.public_artifacts()
    assert "calibration/public/clean.py" in artifacts
    assert "calibration/public/incomplete.py" in artifacts
    assert "calibration/public/service.py" in artifacts
    assert "calibration/public/audit.py" in artifacts


def test_manifest_hash_is_stable_and_nonempty() -> None:
    first = harness.manifest_sha256()
    second = harness.manifest_sha256()
    assert first == second
    assert len(first) == 64


def test_public_fixture_does_not_label_its_own_defects() -> None:
    forbidden = ("DEFECT", "C1", "C2", "C3", "C4", "intended answer")
    for relative in harness.public_artifacts():
        text = (harness.HERE / relative).read_text(encoding="utf-8")
        for marker in forbidden:
            assert marker not in text, (relative, marker)
