"""Tests for the owner-pinned panel full-read dispatch contract."""

from __future__ import annotations

import pytest

from tools.panel_dispatch_contract import (
    CHAIN_AUDIT_MANDATE,
    CROSS_REVIEW_MANDATE,
    FULL_READ_MANDATE,
    INDEPENDENT_FIRST_PASS_MANDATE,
    RECONCILIATION_STATES,
    REPORT_SECTIONS,
    PANEL_ROUTES,
    PanelRoundRecord,
    build_panel_prompt,
    ingest_panel_report,
    text_sha256,
    validate_artifacts,
    validate_panel_prompt,
    validate_panel_report,
    validate_reconciliation,
)

ARTIFACTS = (
    "missions/2026-12-05-horseshoe-tool-gateway/MISSION.md",
    "missions/2026-12-05-horseshoe-tool-gateway/ADDENDUM-01.md",
    "missions/2026-12-05-horseshoe-tool-gateway/IMPLEMENTATION.md",
    "missions/2026-12-05-horseshoe-tool-gateway/EVIDENCE.md",
    "tools/tool_desk_gateway/gateway.py",
    "tests/test_tool_desk_gateway.py",
)

CLAIMS = (
    "Reviewer claim: the gateway implementation and audit chain are complete.",
)
BLIND_ARTIFACTS = tuple(
    artifact for artifact in ARTIFACTS if not artifact.endswith("EVIDENCE.md")
)


def test_contract_roster_is_exactly_the_owner_pinned_four() -> None:
    assert PANEL_ROUTES == (
        "opencode-go/glm-5.3-flash",
        "opencode-go/minimax-m3.1-flash",
        "opencode-go/mimo-v2.6-flash",
        "opencode-go/qwen3.8-flash",
    )


@pytest.mark.parametrize("route", PANEL_ROUTES)
def test_each_pinned_route_gets_the_full_read_mandate(route: str) -> None:
    prompt = build_panel_prompt(
        route, ARTIFACTS, "Assess the gateway.", reviewer_claims=CLAIMS
    )

    assert prompt.route == route
    assert f"Model route: {route}" in prompt.text
    assert FULL_READ_MANDATE in prompt.text
    assert "read/glob/grep" in prompt.text
    for artifact in ARTIFACTS:
        assert f"- {artifact}" in prompt.text
    assert "Opinions only" in prompt.text


def test_prompt_forbids_writes_and_secrets() -> None:
    prompt = build_panel_prompt(
        PANEL_ROUTES[0], ARTIFACTS, "Assess the code.", reviewer_claims=CLAIMS
    )

    lowered = prompt.text.lower()
    assert "do not edit, write, or execute" in lowered
    assert "do not read .env" in lowered
    assert "token files" in lowered
    assert "private keys" in lowered


def test_prompt_contains_chain_audit_cross_review_and_report_sections() -> None:
    claims = (
        "Correctness reviewer says all four panelists returned PASS.",
        "Security reviewer says the token file was never read.",
    )
    prompt = build_panel_prompt(
        PANEL_ROUTES[0],
        ARTIFACTS,
        "Audit the whole chain.",
        reviewer_claims=claims,
    )

    assert CHAIN_AUDIT_MANDATE in prompt.text
    assert CROSS_REVIEW_MANDATE in prompt.text
    for claim in claims:
        assert f"- {claim}" in prompt.text
    for section in REPORT_SECTIONS:
        assert f"## {section}" in prompt.text


def test_prompt_requires_independent_first_pass_before_claims() -> None:
    prompt = build_panel_prompt(
        PANEL_ROUTES[0], ARTIFACTS, "Audit the chain.", reviewer_claims=CLAIMS
    )

    assert INDEPENDENT_FIRST_PASS_MANDATE in prompt.text
    assert prompt.text.index(INDEPENDENT_FIRST_PASS_MANDATE) < prompt.text.index(
        "Claims to challenge:"
    )


def test_refutation_stage_requires_reviewer_claims() -> None:
    with pytest.raises(ValueError, match="refutation"):
        build_panel_prompt(
            PANEL_ROUTES[0], ARTIFACTS, "Audit the chain.", reviewer_claims=()
        )


def test_prompt_reports_sections_in_contract_order() -> None:
    prompt = build_panel_prompt(
        PANEL_ROUTES[0], ARTIFACTS, "Audit the chain.", reviewer_claims=CLAIMS
    )

    positions = [prompt.text.index(f"## {section}") for section in REPORT_SECTIONS]
    assert positions == sorted(positions)


def test_prompt_missing_report_sections_fails_validation() -> None:
    incomplete = "\n".join(
        (FULL_READ_MANDATE, CHAIN_AUDIT_MANDATE, CROSS_REVIEW_MANDATE)
    )

    with pytest.raises(ValueError, match="INDEPENDENTLY VERIFIED"):
        validate_panel_prompt(incomplete)


CITATION_ONE = "tools/panel_dispatch_contract.py:120"
CITATION_TWO = "tests/test_panel_dispatch_contract.py:45"

COMPLIANT_REPORT = (
    f"## INDEPENDENTLY VERIFIED\n- {CITATION_ONE} defines the contract.\n\n"
    f"## ATTEMPTED BREAKS\n- {CITATION_TWO} exercises the negative paths.\n\n"
    "## ASSUMPTIONS CHALLENGED\n- The panel assumes model independence.\n\n"
    "## COULD NOT VERIFY\n- External model weights and hosted behaviour.\n\n"
    "## DISAGREEMENTS\n- None recorded.\n"
)


def _compliant_report_without(missing_section: str) -> str:
    chunks = []
    for section in REPORT_SECTIONS:
        if section == missing_section:
            continue
        if section == "INDEPENDENTLY VERIFIED":
            body = f"- {CITATION_ONE} verified."
        elif section == "ATTEMPTED BREAKS":
            body = f"- {CITATION_TWO} attempted."
        else:
            body = "- Recorded note."
        chunks.append(f"## {section}\n{body}")
    return "\n\n".join(chunks)


def test_validate_panel_report_accepts_compliant_report() -> None:
    validate_panel_report(COMPLIANT_REPORT)


def test_validate_panel_report_accepts_artifacts_present_in_text() -> None:
    validate_panel_report(
        COMPLIANT_REPORT,
        artifacts=(
            "tools/panel_dispatch_contract.py",
            "tests/test_panel_dispatch_contract.py",
        ),
    )


@pytest.mark.parametrize("missing_section", REPORT_SECTIONS)
def test_validate_panel_report_rejects_each_missing_section(missing_section) -> None:
    with pytest.raises(ValueError, match=missing_section):
        validate_panel_report(_compliant_report_without(missing_section))


def test_validate_panel_report_rejects_heading_only_report() -> None:
    heading_only = "\n\n".join(f"## {section}" for section in REPORT_SECTIONS)

    with pytest.raises(ValueError, match="citation"):
        validate_panel_report(heading_only)


def test_validate_panel_report_requires_citation_in_attempted_breaks() -> None:
    text = COMPLIANT_REPORT.replace(
        f"- {CITATION_TWO} exercises the negative paths.",
        "- The negative paths were exercised.",
    )

    with pytest.raises(ValueError, match="ATTEMPTED BREAKS"):
        validate_panel_report(text)


def test_validate_panel_report_rejects_missing_artifact_reference() -> None:
    with pytest.raises(ValueError, match="artifact references"):
        validate_panel_report(
            COMPLIANT_REPORT, artifacts=("docs/ARCHITECTURE.md",)
        )


def test_validate_panel_report_rejects_empty_report() -> None:
    with pytest.raises(ValueError, match="missing"):
        validate_panel_report("PASS")


def test_unknown_route_is_rejected_not_substituted() -> None:
    with pytest.raises(ValueError, match="not owner-pinned"):
        build_panel_prompt("opencode-go/gemini-4-argon", ARTIFACTS, "Assess.")


def test_packet_only_prompt_fails_validation() -> None:
    with pytest.raises(ValueError, match="missing"):
        validate_panel_prompt(
            "You are a panelist. Here is a summary: the gateway looks fine. PASS."
        )


def test_absolute_artifact_is_rejected() -> None:
    with pytest.raises(ValueError, match="repo-relative"):
        build_panel_prompt(
            PANEL_ROUTES[0],
            ("C:/Users/rober/Projects/v-horseshoe-v2/AGENTS.md",),
            "Assess.",
        )


@pytest.mark.parametrize(
    "artifact",
    [
        ".env",
        "config/.env",
        "data/.swarm_api_token",
        "certs/panel.pem",
        "secrets/private.key",
    ],
)
def test_secret_artifact_is_rejected(artifact: str) -> None:
    with pytest.raises(ValueError, match="secret|protected"):
        build_panel_prompt(PANEL_ROUTES[0], (artifact,), "Assess.")


def test_empty_artifacts_are_rejected() -> None:
    with pytest.raises(ValueError, match="at least one"):
        build_panel_prompt(PANEL_ROUTES[0], (), "Assess.")


def test_empty_question_is_rejected() -> None:
    with pytest.raises(ValueError, match="requires a question"):
        build_panel_prompt(PANEL_ROUTES[0], ARTIFACTS, "   ")


def test_non_positive_word_budget_is_rejected() -> None:
    with pytest.raises(ValueError, match="must be positive"):
        build_panel_prompt(PANEL_ROUTES[0], ARTIFACTS, "Assess.", max_words=0)


# ---------------------------------------------------------------------------
# Stage-aware prompt building
# ---------------------------------------------------------------------------


def test_blind_stage_rejects_reviewer_claims() -> None:
    with pytest.raises(ValueError, match="blind"):
        build_panel_prompt(
            PANEL_ROUTES[0],
            BLIND_ARTIFACTS,
            "Assess independently.",
            stage="blind",
            reviewer_claims=CLAIMS,
        )


def test_blind_stage_rejects_verdict_bearing_artifacts() -> None:
    with pytest.raises(ValueError, match="verdict-bearing"):
        build_panel_prompt(
            PANEL_ROUTES[0],
            BLIND_ARTIFACTS
            + ("missions/2026-12-05-horseshoe-tool-gateway/EVIDENCE.md",),
            "Assess independently.",
            stage="blind",
        )


def test_blind_prompt_has_no_claims_section_and_forbids_verdicts() -> None:
    prompt = build_panel_prompt(
        PANEL_ROUTES[0], BLIND_ARTIFACTS, "Assess independently.", stage="blind"
    )

    assert INDEPENDENT_FIRST_PASS_MANDATE in prompt.text
    assert "Claims to challenge" not in prompt.text
    assert "Do not read reviewer verdicts" in prompt.text
    validate_panel_prompt(prompt.text)


def test_refutation_prompt_includes_claims_and_passes_validation() -> None:
    prompt = build_panel_prompt(
        PANEL_ROUTES[0],
        ARTIFACTS,
        "Refute the claims.",
        stage="refutation",
        reviewer_claims=CLAIMS,
    )

    assert CLAIMS[0] in prompt.text
    validate_panel_prompt(prompt.text)


def test_unknown_stage_is_rejected() -> None:
    with pytest.raises(ValueError, match="stage"):
        build_panel_prompt(
            PANEL_ROUTES[0],
            ARTIFACTS,
            "Assess.",
            stage="verdict",
            reviewer_claims=CLAIMS,
        )


# ---------------------------------------------------------------------------
# Artifact allowlist and secret rejection
# ---------------------------------------------------------------------------


def test_validate_artifacts_accepts_code_and_test() -> None:
    assert validate_artifacts(
        ("tools/panel_dispatch_contract.py", "tests/test_panel_dispatch_contract.py")
    ) == (
        "tools/panel_dispatch_contract.py",
        "tests/test_panel_dispatch_contract.py",
    )


@pytest.mark.parametrize(
    "artifact",
    [
        "tools/.env.local",
        "data/swarm_api_token",
        "tools/secrets.json",
        "tools/foo.token",
    ],
)
def test_validate_artifacts_rejects_secret_or_protected(artifact: str) -> None:
    with pytest.raises(ValueError, match="secret|protected"):
        validate_artifacts(("tools/x.py", "tests/test_x.py", artifact))


def test_validate_artifacts_requires_code() -> None:
    with pytest.raises(ValueError, match="implementation source"):
        validate_artifacts(
            (
                "missions/2026-12-05-horseshoe-tool-gateway/MISSION.md",
                "tests/test_x.py",
            )
        )


def test_validate_artifacts_requires_test() -> None:
    with pytest.raises(ValueError, match="test path"):
        validate_artifacts(("tools/x.py", "docs/ARCHITECTURE.md"))


def test_validate_artifacts_require_code_false_allows_docs_only() -> None:
    assert validate_artifacts(("docs/ARCHITECTURE.md",), require_code=False) == (
        "docs/ARCHITECTURE.md",
    )


@pytest.mark.parametrize(
    "artifact", ["README.md", "../tools/x.py", "C:/absolute/x.py"]
)
def test_validate_artifacts_rejects_outside_or_absolute(artifact: str) -> None:
    with pytest.raises(ValueError, match="repo-relative|allowed roots"):
        validate_artifacts(("tools/x.py", "tests/test_x.py", artifact))


# ---------------------------------------------------------------------------
# Provenance records
# ---------------------------------------------------------------------------


def test_text_sha256_is_lowercase_64_hex() -> None:
    digest = text_sha256("panel text")

    assert len(digest) == 64
    assert digest == digest.lower()
    assert all(character in "0123456789abcdef" for character in digest)


def test_panel_prompt_sha256_matches_its_text() -> None:
    prompt = build_panel_prompt(
        PANEL_ROUTES[0], ARTIFACTS, "Audit.", reviewer_claims=CLAIMS
    )

    assert prompt.sha256 == text_sha256(prompt.text)


def test_ingest_panel_report_returns_provenance_record() -> None:
    record = ingest_panel_report(
        route=PANEL_ROUTES[0],
        session_id="ses_test_panel_round",
        stage="refutation",
        prompt_text="prompt text",
        report_text=COMPLIANT_REPORT,
    )

    assert isinstance(record, PanelRoundRecord)
    assert record.route == PANEL_ROUTES[0]
    assert record.session_id == "ses_test_panel_round"
    assert record.stage == "refutation"
    assert record.prompt_sha256 == text_sha256("prompt text")
    assert record.report_sha256 == text_sha256(COMPLIANT_REPORT)


def test_ingest_panel_report_rejects_mismatched_expected_hash() -> None:
    with pytest.raises(ValueError, match="expected report hash"):
        ingest_panel_report(
            route=PANEL_ROUTES[0],
            session_id="ses_test_panel_round",
            stage="refutation",
            prompt_text="prompt text",
            report_text=COMPLIANT_REPORT,
            expected_report_sha256="0" * 64,
        )


def test_ingest_panel_report_rejects_missing_section() -> None:
    with pytest.raises(ValueError, match="missing"):
        ingest_panel_report(
            route=PANEL_ROUTES[0],
            session_id="ses_test_panel_round",
            stage="refutation",
            prompt_text="prompt text",
            report_text=_compliant_report_without("INDEPENDENTLY VERIFIED"),
        )


def test_panel_round_record_rejects_invalid_fields() -> None:
    with pytest.raises(ValueError, match="stage"):
        PanelRoundRecord(
            route=PANEL_ROUTES[0],
            session_id="ses_test",
            stage="verdict",
            prompt_sha256="0" * 64,
            report_sha256="0" * 64,
        )


# ---------------------------------------------------------------------------
# Reconciliation validator
# ---------------------------------------------------------------------------


def test_reconciliation_states_are_exact() -> None:
    assert RECONCILIATION_STATES == ("ACCEPTED", "REFUTED", "WITHDRAWN")


def test_validate_reconciliation_accepts_valid_rows() -> None:
    validate_reconciliation(
        [
            {
                "claim": "Reviewer accepted the audit fix.",
                "disposition": "ACCEPTED",
                "evidence": "tools/tool_desk_gateway/audit.py:117",
            },
            {
                "claim": "Panelist refuted the independence claim.",
                "disposition": "REFUTED",
                "evidence": "tests/test_panel_dispatch_contract.py:39",
            },
            {
                "claim": "Reviewer withdrew the stale-count finding.",
                "disposition": "WITHDRAWN",
                "evidence": "missions/2026-12-05-horseshoe-tool-gateway/EVIDENCE.md:181",
            },
        ]
    )


@pytest.mark.parametrize(
    "row",
    [
        {
            "claim": "A claim",
            "disposition": "MAYBE",
            "evidence": "some evidence",
        },
        {
            "claim": "A claim",
            "disposition": "ACCEPTED",
            "evidence": "   ",
        },
        {
            "claim": "",
            "disposition": "ACCEPTED",
            "evidence": "some evidence",
        },
    ],
)
def test_validate_reconciliation_rejects_bad_rows(row) -> None:
    with pytest.raises(ValueError):
        validate_reconciliation([row])
