"""Static assertion that the mandatory Researcher-delegation invariant is recorded.

Scope honesty: this test proves the invariant is PRESENT AND STRUCTURED in the orchestrator
definition. It does not, and cannot, prove runtime enforcement - there is no harness hook that
can force a delegation. Enforcement evidence is the recorded delegation plus the orchestrator's
reconciliation, reviewed at close-out. See the GOVERNANCE GAP recorded in
docs/OAEP-FLEET-AGENT-ACCESS-POLICY.md.
"""
from pathlib import Path

ORCH = Path(__file__).resolve().parents[1] / ".opencode" / "agents" / "orchestrator.md"
RESEARCHER = Path(__file__).resolve().parents[1] / ".opencode" / "agents" / "researcher.md"

REQUIRED_PHRASES = [
    "MANDATORY RESEARCHER DELEGATION",
    "DETECT -> DELEGATE (researcher) -> RECONCILE -> REPAIR -> TEST -> REVIEW -> EVIDENCE",
    "HYPOTHESES",
    "independently reproduce or refute",
    "may never be used to weaken, delete, or reinterpret a test",
    "REQUIRES OWNER ACTION",
    "not harness-enforced",
]


def test_orchestrator_definition_records_the_invariant():
    import re
    text = re.sub(r"\s+", " ", ORCH.read_text(encoding="utf-8"))
    missing = [p for p in REQUIRED_PHRASES if p not in text]
    assert not missing, f"orchestrator.md is missing invariant elements: {missing}"


def test_researcher_role_exists_to_delegate_to():
    assert RESEARCHER.is_file(), "researcher.md must exist for the invariant to be actionable"
    body = RESEARCHER.read_text(encoding="utf-8")
    assert "read-only" in body.lower() or "read only" in body.lower(), (
        "researcher must be defined as read-only for the invariant to be safe"
    )


def test_invariant_is_declared_non_enforcing():
    """The definition must not overclaim: no harness hook exists to enforce delegation."""
    import re
    text = re.sub(r"\s+", " ", ORCH.read_text(encoding="utf-8"))
    assert "not harness-enforced" in text, (
        "the invariant must state that it is a documented control, not an enforced one"
    )

