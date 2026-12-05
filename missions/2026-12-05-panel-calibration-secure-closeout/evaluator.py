"""Evaluator process for calibration scoring.

The evaluator must run under a separate low-privilege Windows identity with ACL access to
the answer key. This module does not create or verify that OS boundary; it refuses
mismatched configured identities and returns scores/counts only, never key contents.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

LEAD_LABEL = "SCORE ONLY — INDEPENDENT REVIEW REQUIRED"


class EvaluatorError(Exception):
    """Generic evaluator failure; messages must not contain key contents."""


class UnauthorizedSubmission(EvaluatorError):
    """Submission identity is missing or does not match the evaluator configuration."""


@dataclass
class ScoreResult:
    submission_id: str
    fixture_id: str
    model: str
    correct_count: int
    false_positive_count: int
    missing_count: int
    score: float
    evaluator_identity: str
    audit_path: str
    label: str = LEAD_LABEL
    key_exposed: bool = False


@dataclass
class Evaluator:
    key_path: str | Path
    audit_path: str | Path
    evaluator_identity: str
    fixture_id: str
    allowed_submitters: frozenset[str] = field(default_factory=frozenset)

    def _load_key(self) -> dict[str, Any]:
        path = Path(self.key_path)
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:  # no key content in the message
            raise EvaluatorError("answer key unavailable") from exc
        if not isinstance(data, dict) or data.get("fixture_id") != self.fixture_id:
            raise EvaluatorError("answer key fixture mismatch")
        defects = data.get("defects")
        if not isinstance(defects, list):
            raise EvaluatorError("answer key format invalid")
        return data

    def score(self, submission: dict[str, Any]) -> ScoreResult:
        submitter = submission.get("submitter_identity")
        if not isinstance(submitter, str) or not submitter.strip():
            raise UnauthorizedSubmission("submission identity missing")
        if self.allowed_submitters and submitter not in self.allowed_submitters:
            raise UnauthorizedSubmission("submission identity not allowed")
        if not self.evaluator_identity.strip():
            raise UnauthorizedSubmission("evaluator identity not configured")

        key = self._load_key()
        fixture = key["fixture_id"]
        defect_ids = {str(item.get("id")) for item in key["defects"] if isinstance(item, dict)}
        findings = submission.get("finding_ids")
        if not isinstance(findings, list) or not all(isinstance(x, str) for x in findings):
            raise EvaluatorError("submission findings invalid")
        submitted = set(findings)
        correct = submitted & defect_ids
        false_positives = submitted - defect_ids
        missing = defect_ids - submitted
        score = len(correct) / len(defect_ids) if defect_ids else 0.0
        submission_id = hashlib.sha256(
            json.dumps(submission, sort_keys=True, default=str).encode("utf-8")
        ).hexdigest()
        result = ScoreResult(
            submission_id=submission_id,
            fixture_id=fixture,
            model=str(submission.get("model", "unknown")),
            correct_count=len(correct),
            false_positive_count=len(false_positives),
            missing_count=len(missing),
            score=round(score, 4),
            evaluator_identity=self.evaluator_identity,
            audit_path=str(self.audit_path),
        )
        self._audit(result, submitter)
        return result

    def _audit(self, result: ScoreResult, submitter: str) -> None:
        path = Path(self.audit_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        row = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "evaluator_identity": self.evaluator_identity,
            "submitter_identity": submitter,
            "submission_id": result.submission_id,
            "fixture_id": result.fixture_id,
            "model": result.model,
            "correct_count": result.correct_count,
            "false_positive_count": result.false_positive_count,
            "missing_count": result.missing_count,
            "score": result.score,
            "key_exposed": False,
        }
        with path.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(row, sort_keys=True) + "\n")
            handle.flush()
            import os

            os.fsync(handle.fileno())
