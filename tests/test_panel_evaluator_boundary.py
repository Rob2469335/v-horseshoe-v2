"""Evaluator boundary tests: unit scoring/redaction + owner-only ACL skips."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "missions" / "2026-12-05-panel-calibration-secure-closeout"))

from evaluator import Evaluator, EvaluatorError, UnauthorizedSubmission  # noqa: E402


def _fixture(tmp_path: Path) -> tuple[Path, Path, Path]:
    key = tmp_path / "private" / "answer-key.json"
    key.parent.mkdir()
    key.write_text(
        json.dumps(
            {
                "fixture_id": "pilot-fixture",
                "defects": [{"id": "C1"}, {"id": "C2"}],
                "clean_controls": ["clean.py"],
            }
        ),
        encoding="utf-8",
    )
    audit = tmp_path / "audit.jsonl"
    sentinel = tmp_path / "user-data.txt"
    sentinel.write_text("preserve me", encoding="utf-8")
    return key, audit, sentinel


def _evaluator(key: Path, audit: Path) -> Evaluator:
    return Evaluator(
        key_path=key,
        audit_path=audit,
        evaluator_identity="evaluator-test",
        fixture_id="pilot-fixture",
        allowed_submitters=frozenset({"reviewer-test"}),
    )


def test_evaluator_scores_without_exposing_key(tmp_path: Path) -> None:
    key, audit, _ = _fixture(tmp_path)
    result = _evaluator(key, audit).score(
        {
            "submitter_identity": "reviewer-test",
            "model": "m1",
            "fixture": "pilot-fixture",
            "finding_ids": ["C1", "FAKE"],
        }
    )
    assert result.correct_count == 1
    assert result.false_positive_count == 1
    assert result.score == 0.5
    assert result.key_exposed is False
    assert "C1" not in json.dumps(result.__dict__)
    audit_text = audit.read_text(encoding="utf-8")
    assert "C1" not in audit_text
    assert "reviewer-test" in audit_text


def test_unauthorized_submissions_are_rejected(tmp_path: Path) -> None:
    key, audit, _ = _fixture(tmp_path)
    evaluator = _evaluator(key, audit)
    with pytest.raises(UnauthorizedSubmission):
        evaluator.score({"model": "m1", "finding_ids": []})
    with pytest.raises(UnauthorizedSubmission):
        evaluator.score(
            {"submitter_identity": "other", "model": "m1", "finding_ids": []}
        )


def test_malformed_key_error_does_not_include_key_content(tmp_path: Path) -> None:
    key = tmp_path / "private" / "answer-key.json"
    key.parent.mkdir()
    key.write_text("secret-answer-content-not-json", encoding="utf-8")
    evaluator = Evaluator(key, tmp_path / "audit.jsonl", "evaluator-test", "pilot-fixture")
    with pytest.raises(EvaluatorError) as excinfo:
        evaluator.score(
            {"submitter_identity": "reviewer-test", "model": "m1", "finding_ids": []}
        )
    assert "secret-answer-content" not in str(excinfo.value)


def test_existing_user_data_is_preserved(tmp_path: Path) -> None:
    key, audit, sentinel = _fixture(tmp_path)
    _evaluator(key, audit).score(
        {"submitter_identity": "reviewer-test", "model": "m1", "finding_ids": ["C1"]}
    )
    assert sentinel.read_text(encoding="utf-8") == "preserve me"


def test_setup_script_is_dry_run_default_and_owner_gated() -> None:
    script = (
        ROOT
        / "missions"
        / "2026-12-05-panel-calibration-secure-closeout"
        / "scripts"
        / "Setup-EvaluatorBoundary.ps1"
    )
    text = script.read_text(encoding="utf-8")
    assert "[switch]$Execute" in text
    assert "[switch]$OwnerApproved" in text
    assert "icacls" in text
    assert "Get-LocalUser" in text
    assert "New-LocalUser" not in text  # account creation is an explicit owner step
    assert "KeyDirectory" in text


_ACL_SKIP = pytest.mark.skipif(
    os.environ.get("OAEP_EVALUATOR_ACL_TEST") != "1",
    reason="requires separate Windows identities/ACLs; owner-run only",
)


@_ACL_SKIP
def test_reviewer_identity_cannot_read_key() -> None:
    # The owner runs this from the reviewer identity; it is intentionally skipped here.
    raise AssertionError("owner-run ACL test not executed")


@_ACL_SKIP
def test_reviewer_identity_cannot_list_or_overwrite_key() -> None:
    raise AssertionError("owner-run ACL test not executed")


@_ACL_SKIP
def test_evaluator_identity_can_read_key_and_score() -> None:
    raise AssertionError("owner-run ACL test not executed")


@_ACL_SKIP
def test_unauthorized_acl_submission_is_rejected() -> None:
    raise AssertionError("owner-run ACL test not executed")
