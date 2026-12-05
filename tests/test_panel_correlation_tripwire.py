"""Tests for the reviewer-correlation trip-wire (warning, not rejection)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "missions" / "2026-12-05-panel-evidence-calibration"))

from correlation_tripwire import Report, detect_correlation, _sections  # noqa: E402


def _report(name: str, verdict: str, sections: dict[str, str]) -> Report:
    return Report(
        name=name,
        text=f"Overall: {verdict}\n\n"
        + "\n\n".join(f"## {key}\n{value}" for key, value in sections.items()),
    )


def _base(**overrides: str) -> dict[str, str]:
    body = {
        "INDEPENDENTLY VERIFIED": "- `tools/panel_dispatch_contract.py:100` exists.",
        "ATTEMPTED BREAKS": "- `tests/test_panel_dispatch_contract.py:188` covers it.",
        "ASSUMPTIONS CHALLENGED": "- None.",
        "COULD NOT VERIFY": "- None.",
        "DISAGREEMENTS": "- None.",
    }
    body.update(overrides)
    return body


def test_four_identical_pass_without_notes_warns() -> None:
    reports = [_report(name, "PASS", _base()) for name in ("a", "b", "c", "d")]
    result = detect_correlation(reports)
    assert result.warning
    assert any("all PASS" in reason for reason in result.reasons)


def test_near_identical_superficial_changes_warn() -> None:
    first = _report("a", "PASS", _base())
    second_text = _report("b", "PASS", _base()).text.replace("exists", "is present")
    second = Report(name="b", text=second_text)
    result = detect_correlation([first, second])
    assert result.warning
    assert any("near-identical" in reason for reason in result.reasons)


def test_identical_unsupported_claims_warn() -> None:
    reports = [
        _report(name, "PASS", _base(**{"INDEPENDENTLY VERIFIED": "- The widget is safe."}))
        for name in ("a", "b", "c")
    ]
    result = detect_correlation(reports)
    assert result.warning
    assert result.shared_unsupported_claims


def test_same_conclusion_with_different_evidence_not_flagged() -> None:
    first = _report(
        "a",
        "PASS",
        _base(**{"INDEPENDENTLY VERIFIED": "- `tools/panel_dispatch_contract.py:100` exists."}),
    )
    second = _report(
        "b",
        "PASS",
        _base(**{"INDEPENDENTLY VERIFIED": "- `tests/test_panel_dispatch_contract.py:188` exists."}),
    )
    result = detect_correlation([first, second])
    assert not result.warning
    assert result.independent_pairs
    assert any("different files" in reason for reason in result.reasons)


def test_same_file_different_lines_is_not_independent_evidence() -> None:
    first = _report(
        "a",
        "PASS",
        _base(**{"INDEPENDENTLY VERIFIED": "- `tools/panel_dispatch_contract.py:100` exists."}),
    )
    second = _report(
        "b",
        "PASS",
        _base(**{"INDEPENDENTLY VERIFIED": "- `tools/panel_dispatch_contract.py:101` exists."}),
    )
    result = detect_correlation([first, second])
    assert result.warning
    assert not result.independent_pairs


def test_two_shared_unsupported_claims_warn() -> None:
    reports = [
        _report(name, "PASS", _base(**{"INDEPENDENTLY VERIFIED": "- The widget is safe."}))
        for name in ("a", "b")
    ]
    result = detect_correlation(reports)
    assert result.warning
    assert result.shared_unsupported_claims


def test_refutation_is_recorded_not_flagged_as_consensus() -> None:
    reports = [
        _report("a", "PASS", _base()),
        _report(
            "b",
            "FAIL",
            _base(**{"DISAGREEMENTS": "- I refute reviewer A: the evidence is stale."}),
        ),
    ]
    result = detect_correlation(reports)
    assert not result.warning
    assert result.refutations == ["b"]


def test_fake_refutation_does_not_suppress_near_identical_warning() -> None:
    first = _report("a", "PASS", _base())
    second = _report(
        "b",
        "PASS",
        _base(**{"DISAGREEMENTS": "- disagree"}),
    )
    result = detect_correlation([first, second])
    assert result.warning
    assert any("near-identical" in reason for reason in result.reasons)


def test_different_conclusions_with_independent_evidence_not_flagged() -> None:
    reports = [
        _report(
            "a",
            "PASS",
            _base(**{"INDEPENDENTLY VERIFIED": "- `tools/panel_dispatch_contract.py:100` exists."}),
        ),
        _report(
            "b",
            "FAIL",
            _base(**{"INDEPENDENTLY VERIFIED": "- `tests/test_panel_dispatch_contract.py:188` misses X."}),
        ),
    ]
    result = detect_correlation(reports)
    assert not result.warning
    assert result.shared_unsupported_claims == []


def test_sections_and_verdict_parsing_are_stable() -> None:
    report = _report("a", "FAIL", _base())
    sections = _sections(report.text)
    assert set(sections) == {
        "INDEPENDENTLY VERIFIED",
        "ATTEMPTED BREAKS",
        "ASSUMPTIONS CHALLENGED",
        "COULD NOT VERIFY",
        "DISAGREEMENTS",
    }
    assert "FAIL" in report.text


def test_verdict_line_beats_prose_mention() -> None:
    report = Report(
        name="a",
        text="This might FAIL if X.\n\nOverall: PASS\n\n"
        "## INDEPENDENTLY VERIFIED\n- `tools/panel_dispatch_contract.py:100` exists.",
    )
    from correlation_tripwire import _verdict

    assert _verdict(report.text) == "PASS"
    assert _verdict("**Verdict:** FAIL") == "FAIL"
    assert _verdict("A FAIL is possible, but this report has no overall line.") == (
        "NOT_ESTABLISHED"
    )
