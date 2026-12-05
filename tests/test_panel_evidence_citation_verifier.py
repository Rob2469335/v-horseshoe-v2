"""Tests for deterministic citation resolution (no semantic-support claim)."""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "missions" / "2026-12-05-panel-evidence-calibration"))

from citation_verifier import parse_citations, verify_citations  # noqa: E402


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    (root / "a.py").write_text("line one\nline two\nline three\n", encoding="utf-8")
    (root / "empty.py").write_text("", encoding="utf-8")
    return root


def test_resolves_file_and_range(repo: Path) -> None:
    report = verify_citations("See `a.py:1-2` for details.", repo)
    assert report.ok
    assert report.citations[0].excerpt == "line one\nline two"
    assert len(report.citations[0].file_sha256 or "") == 64


def test_resolves_mission_local_citation_with_extra_root(
    repo: Path, tmp_path: Path
) -> None:
    extra = tmp_path / "mission"
    extra.mkdir()
    (extra / "local.py").write_text("local evidence\n", encoding="utf-8")
    report = verify_citations("`local.py:1`", repo, roots=[extra])
    assert report.ok
    assert report.citations[0].excerpt == "local evidence"


def test_fabricated_out_of_range_fails(repo: Path) -> None:
    report = verify_citations("`a.py:999999`", repo)
    assert not report.ok
    assert any("exceeds" in issue for issue in report.issues)


def test_missing_file_fails(repo: Path) -> None:
    report = verify_citations("`missing.py:1`", repo)
    assert not report.ok
    assert any("does not exist" in issue for issue in report.issues)


def test_reversed_range_fails(repo: Path) -> None:
    report = verify_citations("`a.py:3-1`", repo)
    assert not report.ok
    assert any("reversed" in issue for issue in report.issues)


def test_stale_or_wrong_version_hash_fails(repo: Path) -> None:
    stale = hashlib.sha256(b"old content").hexdigest()
    report = verify_citations(
        "`a.py:1`", repo, expected_hashes={"a.py": stale}
    )
    assert not report.ok
    assert any("hash" in issue for issue in report.issues)


def test_case_variant_path_still_uses_expected_hash(repo: Path) -> None:
    stale = hashlib.sha256(b"old content").hexdigest()
    report = verify_citations(
        "`A.py:1`", repo, expected_hashes={"a.py": stale}
    )
    assert not report.ok
    assert any("hash" in issue for issue in report.issues)


def test_malformed_citation_fails(repo: Path) -> None:
    report = verify_citations("`a.py:not-a-line`", repo)
    assert not report.ok
    assert report.malformed


def test_missing_anchor_fails(repo: Path) -> None:
    report = verify_citations("`a.py:1#no-such-anchor`", repo)
    assert not report.ok
    assert any("anchor" in issue for issue in report.issues)


def test_present_anchor_resolves(repo: Path) -> None:
    report = verify_citations("`a.py:1#line one`", repo)
    assert report.ok


def test_multiword_anchor_is_checked_in_full(repo: Path) -> None:
    report = verify_citations("`a.py:1#line two`", repo)
    assert not report.ok
    assert any("anchor" in issue for issue in report.issues)


def test_require_hashes_fails_when_manifest_missing(repo: Path) -> None:
    report = verify_citations("`a.py:1`", repo, require_hashes=True)
    assert not report.ok
    assert any("no expected hash" in issue for issue in report.issues)


def test_numeric_ratio_is_not_treated_as_a_file_citation(repo: Path) -> None:
    report = verify_citations("The ratio is 0.9:1 in the summary.", repo)
    assert report.ok
    assert report.citations == []


def test_path_traversal_and_absolute_paths_fail(repo: Path, tmp_path: Path) -> None:
    (tmp_path / "outside.py").write_text("secret\n", encoding="utf-8")
    for text in ("`../outside.py:1`", "`C:/outside.py:1`"):
        report = verify_citations(text, repo)
        assert not report.ok, text


def test_empty_file_citation_fails(repo: Path) -> None:
    report = verify_citations("`empty.py:1`", repo)
    assert not report.ok


def test_parse_separates_valid_and_malformed() -> None:
    valid, malformed = parse_citations("`a.py:1-2` and `b.py:oops` and `c.py:0`")
    assert [c.raw for c in valid] == ["a.py:1-2", "c.py:0"]
    assert malformed == ["b.py:oops"]


def test_verifier_does_not_claim_semantic_support(repo: Path) -> None:
    report = verify_citations("`a.py:1` says the moon is cheese.", repo)
    assert report.ok  # resolution only
    assert not hasattr(report, "semantic_support")
    assert "semantic" in (verify_citations.__doc__ or "").lower()
