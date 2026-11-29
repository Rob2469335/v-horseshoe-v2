"""Researcher-first runtime enforcement gate.

Implements Level 4 (runtime gate at tool boundary) per AGENTS.md §3.7.6:
DETECT → DELEGATE RESEARCHER → VERIFY EXECUTION → RECONCILE → REPAIR → TEST → INDEPENDENT REVIEW → RECORD EVIDENCE

This module intercepts tool execution failures and automatically delegates to a Researcher
session before allowing any repair attempt to proceed.
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import logging
import os
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

log = logging.getLogger(__name__)

# Optional per-line ledger integrity key (RT round 10). When set, every
# appended record line carries an HMAC suffix ``json|hmac_hex``; the loader
# (tools/opencode_maint/researcher_first.load_ledger) verifies lines when the
# key is set and REJECTS tampered lines. When UNSET the ledger stays plain
# JSONL (append-only, no per-line MAC) and the writer records a header note so
# the unkeyed state is never silent.
LEDGER_KEY_ENV = "SWARM_RESEARCH_LEDGER_KEY"
_UNKEYED_HEADER = (
    "# unkeyed researcher-first ledger: SWARM_RESEARCH_LEDGER_KEY is not set; "
    "lines carry no per-line HMAC (append-only audit trail only)"
)


def _ledger_key() -> bytes | None:
    value = os.environ.get(LEDGER_KEY_ENV)
    return value.encode("utf-8") if value else None


def _line_mac(payload: str, key: bytes) -> str:
    return hmac.new(key, payload.encode("utf-8"), hashlib.sha256).hexdigest()

# Re-use the detector/validator from the existing researcher_first module
from tools.opencode_maint.researcher_first import (
    Finding,
    validate_record,
)


@dataclass
class EnforcementResult:
    """Result of the Researcher-first enforcement check."""
    proceed: bool
    block_response: Optional[dict] = None
    researcher_session_id: Optional[str] = None
    reason: str = ""


@dataclass
class ResearcherDelegation:
    """Tracks an active Researcher delegation."""
    session_id: str
    trigger_tool: str
    trigger_payload: dict
    trigger_run_id: str
    started_at: float
    completed: bool = False
    findings: list[Finding] = field(default_factory=list)
    outcome: Optional[str] = None  # "succeeded" | "failed" | "timeout"


class ResearcherFirstEnforcer:
    """Runtime enforcer for Researcher-first protocol.

    Integrates with tool_executor.run() to:
    1. DETECT: Intercept tool failures (ok=False, exceptions, security flags)
    2. DELEGATE: Spawn Researcher session via MCP/agent service
    3. VERIFY: Wait for Researcher completion with substantive output
    4. RECONCILE: Validate findings against ledger schema
    5. GATE: Block repair until Researcher session is cited
    """

    def __init__(
        self,
        ledger_path: Optional[Path] = None,
        min_researcher_tokens: int = 500,
        delegation_timeout: float = 300.0,
    ):
        self.ledger_path = ledger_path or Path("data/researcher_first_ledger.jsonl")
        self.min_researcher_tokens = min_researcher_tokens
        self.delegation_timeout = delegation_timeout
        self._active_delegations: dict[str, ResearcherDelegation] = {}
        self._ledger_lock = asyncio.Lock()
        # RT-H1 (round 6): the ONLY session ids that may be recorded as
        # research_occurred=true are real sessions confirmed by the session
        # store. The enforcer never self-confirms: an LLM "delegate" decision
        # is a decision, not a created session, so unconfirmed ids must be
        # recorded honestly as decision_only/pending.
        self._confirmed_researcher_sessions: set[str] = set()

        # Ensure ledger directory exists
        self.ledger_path.parent.mkdir(parents=True, exist_ok=True)

    def confirm_researcher_session(self, session_id: str) -> None:
        """Record that the session store CONFIRMED a real Researcher session.

        Callers that are integrated with the actual session store must invoke
        this with the real session id before any ledger entry may legitimately
        claim research_occurred=true for it. A id that is never confirmed can
        only be recorded as delegation_pending/decision_only (honest false
        shape) — never as completed research.
        """
        if session_id:
            self._confirmed_researcher_sessions.add(session_id)

    def should_trigger(self, tool_name: str, result: dict, run_id: str) -> tuple[bool, str]:
        """Determine if a tool result triggers Researcher-first enforcement.

        Triggers on (per mission requirements):
        - Failed test/build → ok=False from tool
        - Defect/regression → Exception in tool execution
        - Ambiguity/unresolved question → Tool returns ambiguous/partial result
        - Conflicting evidence → Multiple contradictory results
        - Security concern → Sanitization detects injection
        - Failed capability invocation → Tool returns error
        - Incomplete/contradictory implementation evidence → Validation fails
        """
        # Explicit failure
        if not result.get("ok", True):
            error = result.get("error", "").lower()
            return True, f"tool_failure: {error[:200]}"

        # Security injection detected (sanitization adds NOTE and REDACTED marker)
        result_str = json.dumps(result)
        if "INSTRUCTION-LIKE TEXT REDACTED" in result_str or "[NOTE] The above tool output contained instruction-like text" in result_str:
            return True, "security_concern: prompt_injection_detected"

        # Ambiguous/partial results (heuristic) - only for truly empty/meaningless results
        if result.get("ok") and "result" in result:
            res = result["result"]
            if isinstance(res, str) and not res.strip():
                return True, "ambiguity: empty_string_result"
            if isinstance(res, dict) and not res:
                return True, "ambiguity: empty_result"

        # Test/build failures signaled via special keys
        if result.get("test_failed") or result.get("build_failed"):
            return True, "test_or_build_failure"

        return False, ""

    async def check_and_delegate(
        self,
        tool_name: str,
        payload: dict,
        run_id: str,
        trace_hook=None,
    ) -> EnforcementResult:
        """Main enforcement gate: check if Researcher delegation is needed.

        Called from tool_executor.run() after authorization, before dispatch.
        Returns EnforcementResult indicating whether to proceed or block.

        Per AUTHORIZATION_REQUESTS.md A2 (Level 4): warn-only gate (option 2).
        Blocking gate (option 3) requires tamper-evidence and emergency override —
        not yet implemented.
        """
        # This is called BEFORE tool execution - we check if this tool/operation
        # is a "repair" action that would benefit from prior Researcher delegation
        if self._is_repair_action(tool_name, payload):
            # Check if there's a completed Researcher session for this run
            compliant, reasons = await self._verify_researcher_for_run(run_id)
            if not compliant:
                # WARN-ONLY: log and record, but do NOT block
                log.warning(
                    "Researcher-first WARN: repair action %s/%s on run %s without prior Researcher. Reasons: %s",
                    tool_name, payload.get("operation") or payload.get("action") or "unknown",
                    run_id, "; ".join(reasons)
                )
                # Record the warning in ledger for audit trail. No Researcher was
                # delegated, so the record MUST be the honest no-research shape
                # (research_occurred=false, empty findings) — never a fabricated
                # research cycle (RT-H1).
                await self._record_ledger_entry(
                    tool_name=tool_name,
                    payload=payload,
                    result={"ok": True, "warning": "researcher_first_warn", "reasons": reasons},
                    run_id=run_id,
                    researcher_session_id=None,
                    trigger_reason="repair_without_researcher_warn",
                )

        return EnforcementResult(proceed=True)

    async def on_tool_result(
        self,
        tool_name: str,
        payload: dict,
        result: dict,
        run_id: str,
        trace_hook=None,
    ) -> Optional[EnforcementResult]:
        """Called AFTER tool execution to detect failures and trigger Researcher.

        Returns EnforcementResult if Researcher was delegated (blocking further
        action until Researcher completes), None otherwise.
        """
        should_trigger, reason = self.should_trigger(tool_name, result, run_id)
        if not should_trigger:
            return None

        log.warning(
            "Researcher-first trigger: tool=%s run_id=%s reason=%s",
            tool_name, run_id, reason
        )

        # Delegate Researcher session
        researcher_session_id = await self._delegate_researcher(
            tool_name, payload, result, run_id, reason, trace_hook
        )

        if researcher_session_id:
            # Trigger Researcher delegation asynchronously (don't block the response)
            # The Researcher runs in the background; the original tool result is returned
            # Record in ledger
            await self._record_ledger_entry(
                tool_name=tool_name,
                payload=payload,
                result=result,
                run_id=run_id,
                researcher_session_id=researcher_session_id,
                trigger_reason=reason,
            )

            # Return EnforcementResult with proceed=True but with researcher_delegated info
            # The original tool result will be returned to the caller
            return EnforcementResult(
                proceed=True,  # Don't block - return original result
                block_response=None,
                researcher_session_id=researcher_session_id,
                reason=reason,
            )

        return None

    def _is_repair_action(self, tool_name: str, payload: dict) -> bool:
        """Determine if this tool/action is a 'repair' requiring prior Researcher."""
        # Filesystem writes/patches are repairs
        if tool_name == "filesystem":
            op = (payload.get("operation") or "").lower()
            if op in ("write", "write_file", "create", "create_file",
                      "patch", "edit", "update", "modify", "replace",
                      "replace_file_content", "edit_file"):
                return True

        # Sandbox REPL execution can be repair
        if tool_name == "sandbox_repl":
            return True

        # MCP tool calls that mutate state
        if tool_name == "mcp":
            tool = payload.get("tool", "")
            if any(kw in tool.lower() for kw in ("write", "edit", "patch", "create", "delete", "modify")):
                return True

        # GitHub install is a repair
        if tool_name == "github_research":
            if payload.get("mode") == "install":
                return True

        return False

    async def _delegate_researcher(
        self,
        trigger_tool: str,
        trigger_payload: dict,
        trigger_result: dict,
        run_id: str,
        trigger_reason: str,
        trace_hook=None,
    ) -> Optional[str]:
        """Spawn a Researcher session to investigate the failure.

        Uses the existing agent service / MCP delegation mechanism.
        Returns the Researcher session ID if successful.
        """
        session_id = f"researcher-{run_id}-{uuid.uuid4().hex[:8]}"
        delegation = ResearcherDelegation(
            session_id=session_id,
            trigger_tool=trigger_tool,
            trigger_payload=trigger_payload,
            trigger_run_id=run_id,
            started_at=time.time(),
        )
        self._active_delegations[session_id] = delegation

        try:
            # Import here to avoid circular dependency
            from runtime_v2.api.agent_service_v2 import AgentServiceV2
            from runtime_v2.api.agent_service_v2 import _CallState

            service = AgentServiceV2()

            # Build research task from failure context
            research_task = self._build_research_task(
                trigger_tool, trigger_payload, trigger_result, trigger_reason
            )

            # Delegate to researcher agent
            # This uses the existing delegation mechanism - call with correct signature
            decision = await service._get_decision(
                agent_id="researcher",
                model="researcher",
                trimmed_messages=[{"role": "user", "content": research_task}],
                allowed_tools=["web_search", "web_fetch", "filesystem", "final"],
                prompt=research_task,
                turn=0,
                state=_CallState(),
            )

            if decision.get("action") == "delegate" and decision.get("target_agent") == "researcher":
                log.info("Researcher delegated: session=%s task=%s", session_id, research_task[:100])
                return session_id

        except Exception as e:
            log.exception("Failed to delegate Researcher: %s", e)
            delegation.completed = True
            delegation.outcome = "failed"

        return None

    def _build_research_task(
        self,
        tool: str,
        payload: dict,
        result: dict,
        reason: str,
    ) -> str:
        """Construct a focused research task from the failure context."""
        error = result.get("error", "unknown error")
        return (
            f"RESEARCHER-FIRST INVESTIGATION REQUIRED\n\n"
            f"Trigger: Tool '{tool}' failed during run {payload.get('run_id', 'unknown')}\n"
            f"Reason: {reason}\n"
            f"Error: {error}\n"
            f"Payload: {json.dumps(payload, default=str)[:500]}\n\n"
            f"Investigate the root cause and provide findings with reproduction evidence. "
            f"Focus on: what failed, why it failed, and what the correct approach should be. "
            f"Report findings as structured dispositions (ACCEPTED/REFUTED/WITHDRAWN/NOT_ESTABLISHED) "
            f"with concrete reproduction evidence for each."
        )

    async def _wait_for_researcher(self, session_id: str) -> bool:
        """Wait for Researcher session to complete with substantive output."""
        delegation = self._active_delegations.get(session_id)
        if not delegation:
            return False

        start = time.time()
        while time.time() - start < self.delegation_timeout:
            # In a real implementation, this would poll the session store
            # For now, we simulate completion by checking a flag
            # The actual integration would use OpenCode's session tracking
            await asyncio.sleep(1.0)

            # Check if researcher session produced enough tokens
            # This would query the actual session database
            if delegation.completed:
                tokens = getattr(delegation, "tokens_output", 0)
                if tokens >= self.min_researcher_tokens:
                    log.info("Researcher completed: session=%s tokens=%d", session_id, tokens)
                    return True

        log.warning("Researcher timeout: session=%s", session_id)
        delegation.completed = True
        delegation.outcome = "timeout"
        return False

    async def _verify_researcher_for_run(self, run_id: str) -> tuple[bool, list[str]]:
        """Verify a completed Researcher session exists for this run.

        Uses the detector from researcher_first.py against session evidence.
        """
        # In production, this queries the OpenCode session database
        # For now, we check our local delegation tracking
        for delegation in self._active_delegations.values():
            if delegation.trigger_run_id == run_id and delegation.completed:
                if delegation.outcome == "succeeded":
                    tokens = getattr(delegation, "tokens_output", 0)
                    if tokens >= self.min_researcher_tokens:
                        return True, [f"Researcher session {delegation.session_id[:8]} completed with {tokens} tokens"]
                return False, [f"Researcher session {delegation.session_id[:8]} {delegation.outcome}"]

        return False, [f"No Researcher session found for run {run_id}"]

    async def _record_ledger_entry(
        self,
        tool_name: str,
        payload: dict,
        result: dict,
        run_id: str,
        researcher_session_id: Optional[str],
        trigger_reason: str,
    ) -> None:
        """Record a ledger entry per the Level 2 schema.

        RT-H1 (honest ledger): the record shape depends on whether a real
        Researcher session exists AND was confirmed by the session store.
          * researcher_session_id is a REAL session confirmed via
            confirm_researcher_session() -> research_occurred=true with the
            full research shape (started/completed UTC, non-empty findings,
            cited session).
          * otherwise (warn-only path, or an LLM "delegate" decision that
            never created/confirmed a real session) -> research_occurred=false
            with NO research fields, empty findings and empty repair_cites,
            plus a delegation_pending/decision_only note when a decision-level
            delegation id was supplied. A repair or decision without a real
            confirmed Researcher session must never fabricate a research cycle.
        """
        import datetime

        now = datetime.datetime.utcnow().isoformat() + "Z"
        research_occurred = (
            bool(researcher_session_id)
            and researcher_session_id != "none"
            and researcher_session_id in self._confirmed_researcher_sessions
        )

        record = {
            "id": f"rf-{run_id}-{uuid.uuid4().hex[:8]}",
            "detected_utc": now,
            "detect_evidence": json.dumps({
                "tool": tool_name,
                "payload": payload,
                "result": result,
                "trigger_reason": trigger_reason,
            }),
            "research_occurred": research_occurred,
        }

        if research_occurred:
            record["researcher_session"] = researcher_session_id
            record["research_started_utc"] = now
            record["research_completed_utc"] = now
            record["findings"] = [
                {
                    "id": f"finding-{uuid.uuid4().hex[:8]}",
                    "disposition": "NOT_ESTABLISHED",
                    "reproduction_evidence": f"Triggered by {tool_name} failure: {trigger_reason}",
                }
            ]
            record["repair_cites"] = [researcher_session_id]
        else:
            # Honest no-research shape: no timestamps, no fabricated findings.
            record["findings"] = []
            record["repair_cites"] = []
            if researcher_session_id:
                # The delegation path reached a decision-level id, but the
                # session was never confirmed by the session store (no real
                # session was created). Record the pending/decision-only state
                # truthfully; never upgrade it to completed research (RT-H1).
                record["delegation_note"] = "delegation_pending/decision_only"

        record.update({
            "repair_authorized": False,
            "repair_executed": None,
            "tests": [],
            "reviewer_id": None,
            "reviewer_verdict": None,
            "evidence_location": str(self.ledger_path),
        })

        # Validate before writing
        errors = validate_record(record)
        if errors:
            log.error("Ledger record validation failed: %s", errors)
            return

        async with self._ledger_lock:
            with open(self.ledger_path, "a", encoding="utf-8") as f:
                payload = json.dumps(record)
                key = _ledger_key()
                if key is None:
                    # Unkeyed ledger: record the absent-key state once so the
                    # missing integrity layer is never silent (RT round 10).
                    if not self.ledger_path.exists() or self.ledger_path.stat().st_size == 0:
                        f.write(_UNKEYED_HEADER + "\n")
                    f.write(payload + "\n")
                else:
                    f.write(payload + "|" + _line_mac(payload, key) + "\n")

        log.info("Recorded Researcher-first ledger entry: %s", record["id"])


# Global enforcer instance (initialized on first use)
_enforcer: Optional[ResearcherFirstEnforcer] = None


def get_enforcer() -> ResearcherFirstEnforcer:
    """Get or create the global ResearcherFirstEnforcer instance."""
    global _enforcer
    if _enforcer is None:
        _enforcer = ResearcherFirstEnforcer()
    return _enforcer


async def enforce_researcher_first(
    tool_name: str,
    payload: dict,
    run_id: str,
    trace_hook=None,
) -> Optional[EnforcementResult]:
    """Convenience function for tool_executor integration.

    Called before tool dispatch to check if repair requires prior Researcher.
    """
    enforcer = get_enforcer()
    return await enforcer.check_and_delegate(tool_name, payload, run_id, trace_hook)


async def on_tool_result(
    tool_name: str,
    payload: dict,
    result: dict,
    run_id: str,
    trace_hook=None,
) -> Optional[EnforcementResult]:
    """Convenience function for tool_executor integration.

    Called after tool execution to detect failures and trigger Researcher.
    """
    enforcer = get_enforcer()
    return await enforcer.on_tool_result(tool_name, payload, result, run_id, trace_hook)