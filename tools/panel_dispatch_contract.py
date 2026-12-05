"""Deterministic contract for architecture/opinion panel dispatch.

The Go Opinion Panel is advisory, but its opinions are only meaningful when the
panelist reads the actual artifacts. This module makes the full-read mandate a
testable part of every panel prompt instead of an ad-hoc convention.

Contract:
- exactly the four owner-pinned Go routes, no substitution;
- a full-read mandate over named repository artifacts;
- explicit secret exclusions (``.env``, token files, private keys, protected data);
- no write, shell, git, or authorization authority for panelists.

The contract enforces prompt construction. It does not prove a dispatch happened;
the orchestrator must still verify the served model identity and record the
session evidence.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from tools.panel_citation_verifier import verify_citations

PANEL_ROUTES: tuple[str, ...] = (
    "opencode-go/glm-5.3-flash",
    "opencode-go/minimax-m3.1-flash",
    "opencode-go/mimo-v2.6-flash",
    "opencode-go/qwen3.8-flash",
)

FULL_READ_MANDATE = (
    "Read the actual repository artifacts before forming an opinion: the mission, "
    "addendum, implementation, tests, and evidence files. Do not rely on this "
    "prompt's summary. You may use read/glob/grep on the repository. Do not read "
    ".env, token files, private keys, or protected data; do not edit, write, or "
    "execute shell/git/commands. Your opinion is advisory only."
)

CHAIN_AUDIT_MANDATE = (
    "Audit the entire chain, not only the code: mission, addendum, research, "
    "evidence, tests, reviewer claims, authorization boundaries, and secret/token "
    "handling. A green implementation does not excuse a process or "
    "security-boundary violation; report it."
)

CROSS_REVIEW_MANDATE = (
    "Try to show how the correctness reviewer, the security reviewer, and other "
    "panelists could be wrong. Re-check their load-bearing claims against the "
    "files yourself. Report disagreement with evidence, not deference."
)

INDEPENDENT_FIRST_PASS_MANDATE = (
    "Form your own conclusion from the artifacts before reading any reviewer "
    "claims. Do not anchor on their verdicts; record your independent view "
    "first, then explicitly test each claim."
)

REPORT_SECTIONS = (
    "INDEPENDENTLY VERIFIED",
    "ATTEMPTED BREAKS",
    "ASSUMPTIONS CHALLENGED",
    "COULD NOT VERIFY",
    "DISAGREEMENTS",
)

PANEL_STAGES = ("blind", "refutation")

BLIND_STAGE_INSTRUCTION = (
    "Do not read reviewer verdicts, evidence verdicts, prior panel reports, or "
    "reconciliation records before recording your own independent conclusion."
)

VERDICT_BEARING_ARTIFACTS = frozenset(
    {"EVIDENCE.md", "PANEL-PROTOCOL-AUDIT.md", "PANEL-RECONCILIATION.md"}
)

ALLOWED_ARTIFACT_ROOTS = (
    "missions",
    "tools",
    "tests",
    "docs",
    "swarm_os",
    "runtime_v2",
    "organism_console",
    "skills",
)

IMPLEMENTATION_SUFFIXES = (".py", ".ts", ".tsx", ".js", ".ps1")

RECONCILIATION_STATES = ("ACCEPTED", "REFUTED", "WITHDRAWN")

_SECRET_NAMES = frozenset(
    {".env", ".envrc", "secrets.json", "credentials", "id_rsa", "id_ed25519"}
)
_SECRET_SUFFIXES = (".token", ".pem", ".key", ".p12", ".pfx")
_PROTECTED_PATH_PARTS = ("swarm_api_token", "oaep-v4-remediation/platform/data")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_FILE_LINE_RE = re.compile(r"[\w./\\-]+\.\w+:\d+")


def text_sha256(text: str) -> str:
    """Return the lowercase SHA-256 hex digest of UTF-8 text."""

    if not isinstance(text, str):
        raise TypeError("text_sha256 requires a string")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class PanelPrompt:
    """A validated prompt for one owner-pinned panel route."""

    route: str
    text: str

    @property
    def sha256(self) -> str:
        return text_sha256(self.text)


def _validate_artifact(artifact: str) -> str:
    if not isinstance(artifact, str) or not artifact.strip():
        raise ValueError("panel artifact paths must not be empty")
    path = Path(artifact)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError(f"panel artifact must be repo-relative: {artifact!r}")

    lowered = path.as_posix().lower()
    name = path.name.lower()
    if (
        name in _SECRET_NAMES
        or name.startswith(".env.")
        or name.endswith(_SECRET_SUFFIXES)
        or any(part == "credentials" for part in lowered.split("/"))
    ):
        raise ValueError(f"panel artifact is a secret/credential path: {artifact!r}")
    if (
        lowered.startswith("data/")
        or "swarm_api_token" in lowered
        or any(part in lowered for part in _PROTECTED_PATH_PARTS)
    ):
        raise ValueError(f"panel artifact is protected data: {artifact!r}")

    if lowered != "agents.md" and not any(
        lowered.startswith(root + "/") for root in ALLOWED_ARTIFACT_ROOTS
    ):
        raise ValueError(f"panel artifact is outside the allowed roots: {artifact!r}")
    return path.as_posix()


def validate_artifacts(
    artifacts: Sequence[str], *, require_code: bool = True
) -> tuple[str, ...]:
    """Validate and normalize panel artifacts against the allowlist.

    With ``require_code=True`` at least one implementation source and at least
    one test path are required. Secret, protected, absolute, and out-of-root
    paths always fail closed.
    """

    if isinstance(artifacts, (str, bytes)) or not isinstance(artifacts, Sequence):
        raise ValueError("panel artifacts must be a sequence of paths")
    if not artifacts:
        raise ValueError("panel requires at least one repository artifact")

    normalized = tuple(_validate_artifact(artifact) for artifact in artifacts)

    def is_test_path(artifact: str) -> bool:
        return artifact.startswith("tests/") or Path(artifact).name.startswith("test_")

    if require_code:
        has_code = any(
            Path(artifact).suffix.lower() in IMPLEMENTATION_SUFFIXES
            and not is_test_path(artifact)
            for artifact in normalized
        )
        if not has_code:
            raise ValueError(
                "panel artifacts require at least one implementation source "
                f"({', '.join(IMPLEMENTATION_SUFFIXES)})"
            )
        if not any(is_test_path(artifact) for artifact in normalized):
            raise ValueError(
                "panel artifacts require at least one test path (tests/ or test_*)"
            )
    return normalized


def _missing_report_sections(text: str) -> list[str]:
    """Return required section headings absent as standalone lines."""

    headings = {line.strip() for line in text.split("\n")}
    return [
        section for section in REPORT_SECTIONS if f"## {section}" not in headings
    ]


def build_panel_prompt(
    route: str,
    artifacts: Sequence[str],
    question: str,
    *,
    stage: str = "refutation",
    reviewer_claims: Sequence[str] = (),
    max_words: int = 250,
) -> PanelPrompt:
    """Build a stage-aware full-read panel prompt for an owner-pinned route.

    ``stage="blind"`` forbids reviewer claims and verdict-bearing artifacts;
    ``stage="refutation"`` requires at least one reviewer claim. Unknown stages
    fail closed.
    """

    if route not in PANEL_ROUTES:
        raise ValueError(
            f"panel route is not owner-pinned: {route!r}; "
            f"allowed: {', '.join(PANEL_ROUTES)}"
        )
    if not artifacts:
        raise ValueError("panel prompt requires at least one repository artifact")
    if not question.strip():
        raise ValueError("panel prompt requires a question")
    if max_words <= 0:
        raise ValueError("panel prompt max_words must be positive")
    if stage not in PANEL_STAGES:
        raise ValueError(
            f"unknown panel stage: {stage!r}; allowed: {', '.join(PANEL_STAGES)}"
        )

    normalized = validate_artifacts(artifacts)
    claims = [claim.strip() for claim in reviewer_claims if claim.strip()]
    if stage == "blind":
        if claims:
            raise ValueError("blind stage must not receive reviewer claims")
        blocked = [
            artifact
            for artifact in normalized
            if Path(artifact).name in VERDICT_BEARING_ARTIFACTS
        ]
        if blocked:
            raise ValueError(
                "blind stage must not read verdict-bearing artifacts: "
                + ", ".join(blocked)
            )
    elif not claims:
        raise ValueError("refutation stage requires at least one reviewer claim")

    lines = [
        f"Independent full-read panel opinion. Model route: {route}.",
        "",
        FULL_READ_MANDATE,
        "",
        CHAIN_AUDIT_MANDATE,
        "",
        CROSS_REVIEW_MANDATE,
        "",
        "Artifacts to read:",
        *[f"- {artifact}" for artifact in normalized],
        "",
        INDEPENDENT_FIRST_PASS_MANDATE,
        "",
    ]
    if stage == "blind":
        lines.extend([BLIND_STAGE_INSTRUCTION, ""])
    else:
        lines.append("Claims to challenge:")
        lines.extend(f"- {claim}" for claim in claims)
        lines.append("")
    lines.extend(
        [
            "Question:",
            question.strip(),
            "",
            f"Reply concisely (max {max_words} words). Reply in exactly these "
            "sections, in this order:",
            *[f"## {section}" for section in REPORT_SECTIONS],
            "",
            "Use PASS or FAIL for the overall verdict; include blocking findings "
            "with file:line and list files you could not read. Opinions only; do "
            "not claim tests were run.",
        ]
    )
    text = "\n".join(lines)
    validate_panel_prompt(text)
    return PanelPrompt(route=route, text=text)


def validate_panel_prompt(text: str) -> None:
    """Fail closed when a panel prompt is packet-only or incomplete."""

    missing = [
        marker
        for marker in (
            FULL_READ_MANDATE,
            CHAIN_AUDIT_MANDATE,
            CROSS_REVIEW_MANDATE,
            INDEPENDENT_FIRST_PASS_MANDATE,
        )
        if marker not in text
    ]
    missing.extend(
        f"## {section}" for section in _missing_report_sections(text)
    )
    if missing:
        raise ValueError(
            "panel prompt is not a full-read contract; missing: "
            + "; ".join(repr(marker) for marker in missing)
        )


def _section_bodies(text: str) -> dict[str, str]:
    """Extract each required report section body, keyed by section name."""

    bodies: dict[str, list[str]] = {section: [] for section in REPORT_SECTIONS}
    current: str | None = None
    for line in text.split("\n"):
        stripped = line.strip()
        matched = next(
            (section for section in REPORT_SECTIONS if stripped == f"## {section}"),
            None,
        )
        if matched is not None:
            current = matched
            continue
        if current is not None:
            bodies[current].append(line)
    return {section: "\n".join(lines).strip() for section, lines in bodies.items()}


def validate_panel_report(
    text: str, artifacts: Sequence[str] | None = None
) -> None:
    """Fail closed on a structurally or evidentially incomplete report.

    Requires all five section headings, at least one file:line citation in
    INDEPENDENTLY VERIFIED and in ATTEMPTED BREAKS, and (when supplied) every
    artifact path to appear in the report text.
    """

    missing = _missing_report_sections(text)
    if missing:
        raise ValueError(
            "panel report is missing required sections: " + ", ".join(missing)
        )

    bodies = _section_bodies(text)
    uncited = [
        section
        for section in ("INDEPENDENTLY VERIFIED", "ATTEMPTED BREAKS")
        if not _FILE_LINE_RE.search(bodies[section])
    ]
    if uncited:
        raise ValueError(
            "panel report requires at least one file:line citation in: "
            + ", ".join(uncited)
        )

    if artifacts is not None:
        normalized = validate_artifacts(artifacts, require_code=False)
        absent = [artifact for artifact in normalized if artifact not in text]
        if absent:
            raise ValueError(
                "panel report is missing artifact references: " + ", ".join(absent)
            )


@dataclass(frozen=True)
class PanelRoundRecord:
    """Provenance record for one panel round."""

    route: str
    session_id: str
    stage: str
    prompt_sha256: str
    report_sha256: str

    def __post_init__(self) -> None:
        if self.route not in PANEL_ROUTES:
            raise ValueError(f"panel route is not owner-pinned: {self.route!r}")
        if not isinstance(self.session_id, str) or not self.session_id.strip():
            raise ValueError("panel record requires a non-empty session_id")
        if self.stage not in PANEL_STAGES:
            raise ValueError(
                f"unknown panel stage: {self.stage!r}; allowed: {', '.join(PANEL_STAGES)}"
            )
        for field in ("prompt_sha256", "report_sha256"):
            value = getattr(self, field)
            if not isinstance(value, str) or not _SHA256_RE.fullmatch(value):
                raise ValueError(
                    f"{field} must be 64 lowercase hex characters"
                )


def ingest_panel_report(
    *,
    route: str,
    session_id: str,
    stage: str,
    prompt_text: str,
    report_text: str,
    artifacts: Sequence[str] | None = None,
    expected_report_sha256: str | None = None,
    repo_root: str | Path | None = None,
) -> PanelRoundRecord:
    """Validate a panel report, resolve citations, and return provenance."""

    if stage not in PANEL_STAGES:
        raise ValueError(
            f"unknown panel stage: {stage!r}; allowed: {', '.join(PANEL_STAGES)}"
        )
    validate_panel_report(report_text, artifacts)
    if repo_root is not None:
        citation_report = verify_citations(report_text, repo_root)
        if not citation_report.ok:
            raise ValueError(
                "panel report contains unresolved citations: "
                + "; ".join(citation_report.issues)
            )
    report_sha256 = text_sha256(report_text)
    if (
        expected_report_sha256 is not None
        and expected_report_sha256 != report_sha256
    ):
        raise ValueError("expected report hash does not match the ingested report")
    return PanelRoundRecord(
        route=route,
        session_id=session_id,
        stage=stage,
        prompt_sha256=text_sha256(prompt_text),
        report_sha256=report_sha256,
    )


def validate_reconciliation(rows: Sequence[Mapping[str, object]]) -> None:
    """Validate ACCEPTED/REFUTED/WITHDRAWN reconciliation rows."""

    if isinstance(rows, (str, bytes)) or not isinstance(rows, Sequence):
        raise ValueError("reconciliation rows must be a sequence of mappings")
    for index, row in enumerate(rows):
        if not isinstance(row, Mapping):
            raise ValueError(f"reconciliation row {index} must be a mapping")
        claim = row.get("claim")
        if not isinstance(claim, str) or not claim.strip():
            raise ValueError(f"reconciliation row {index} requires a non-empty claim")
        disposition = row.get("disposition")
        if disposition not in RECONCILIATION_STATES:
            raise ValueError(
                f"reconciliation row {index} has unknown disposition: {disposition!r}"
            )
        evidence = row.get("evidence")
        if not isinstance(evidence, str) or not evidence.strip():
            raise ValueError(
                f"reconciliation row {index} requires non-empty evidence"
            )
