"""
agent_runtime.py - Agent runtime for Horseshoe Swarm.
Provides AgentRuntime that gives agents access to capability tools
through the CapabilityToolExecutor.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional
from swarm_os.tool_runtime import CapabilityToolExecutor

logger = logging.getLogger(__name__)


class AgentRuntime:
    """
    Runtime environment for agent execution with tool access.
    """

    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or {}
        self.tool_executor = CapabilityToolExecutor(config=config)
        self._active_tools: set[str] = set(self.tool_executor.get_capabilities())
        self.approved_actions: list[dict] = []
        logger.info(
            "Initialized AgentRuntime with %d active tools", len(self._active_tools)
        )

    def list_tools(self) -> List[str]:
        return list(self._active_tools)

    def enable_tool(self, capability_name: str) -> None:
        capability_name = capability_name.lower().strip()
        available = self.tool_executor.get_capabilities()
        if capability_name not in available:
            raise KeyError(
                f"Tool '{capability_name}' not available. Available: {available}"
            )
        self._active_tools.add(capability_name)
        logger.info("Enabled tool '%s'", capability_name)

    def disable_tool(self, capability_name: str) -> None:
        capability_name = capability_name.lower().strip()
        if capability_name in self._active_tools:
            self._active_tools.remove(capability_name)
            logger.info("Disabled tool '%s'", capability_name)

    def is_state_changing(self, tool_name: str, payload: Any) -> bool:
        tool_name = tool_name.lower().strip()
        if not isinstance(payload, dict):
            return False
        if tool_name == "filesystem":
            # Normalize operation aliases the SAME way filesystem_handler does
            # (write_file/create_file/save/put -> write; patch_file/edit/... ->
            # patch). Before this, the legacy /tools/execute path could smuggle a
            # file WRITE past the approval gate by sending operation="write_file"
            # (is_state_changing only recognized "write"/"patch"/"delete").
            op = payload.get("operation", "").lower().strip()
            if op in ("write", "write_file", "create", "create_file", "save", "put"):
                return True
            if op in (
                "patch",
                "patch_file",
                "edit",
                "edit_file",
                "update",
                "modify",
                "replace",
                "replace_file_content",
            ):
                return True
            return op in ("delete", "remove", "rm")
        if tool_name == "sandbox_repl":
            # pytest EXECUTES arbitrary test code in a subprocess — the same
            # class of primitive as the python/powershell branches, so it must
            # not be dispatchable without approval via the legacy path.
            lang = payload.get("language", "").lower().strip()
            return lang in ("python", "powershell", "pytest")
        if tool_name == "playwright":
            # Browser INPUT operations drive the persistent, logged-in browser
            # (clicks, typed text, form fills, key presses) — the same set the
            # approval registry treats as ALWAYS_CONFIRM. Without this, the
            # legacy /tools/execute path dispatches them with NO approval.
            op = payload.get("operation", "").lower().strip()
            return op in (
                "browser_click",
                "click",
                "browser_type",
                "type",
                "browser_fill_form",
                "fill_form",
                "browser_press_key",
                "press",
                "select",
                "scroll",
            )
        if tool_name == "mcp":
            # External MCP tools (sqlite/db writes, memory, context etc.) can
            # be state-changing on arbitrary stores — keep them behind the gate.
            return True
        if tool_name == "github_research":
            # The install mode runs an installer script; treat the whole tool as
            # state-changing so the legacy path cannot invoke it unapproved.
            return True
        return False

    async def call_tool(
        self, capability_name: str, payload: Any, cache_key: Optional[str] = None
    ) -> Any:
        """
        Call a tool by capability name, correctly passing cache keys to execution engine.
        """
        capability_name = capability_name.lower().strip()

        # mcp:<server>:<tool> — delegate to the runtime_v2 pre-action
        # authorization gate (run()), so the SAME policy (time-boxed trust
        # grants, DENY-final, ALWAYS_CONFIRM, SWARM_F1_OFFLINE_MCP) governs the
        # legacy /tools/execute path. The capability NAME is authoritative: the
        # server/tool are parsed from the name, never taken from the caller
        # payload. Unregistered server/tool = not found (KeyError -> 404).
        if capability_name.startswith("mcp:"):
            parts = capability_name.split(":")
            if len(parts) != 3:
                raise KeyError(capability_name)

            # FRESH non-spawning registration read: only tools the manager has
            # ACTUALLY loaded may be called; anything else is not found.
            # The lookup is case-normalized (server/name lowercased) so a
            # registry that advertises mixed case still resolves the already-
            # lowercased capability name (no behavior change for lowercase
            # registries).
            from runtime_v2.services.tool_executor import get_loaded_mcp_tools

            lookup = {
                f"{t['server'].lower()}:{t['name'].lower()}"
                for t in get_loaded_mcp_tools()
            }
            if f"{parts[1]}:{parts[2]}" not in lookup:
                raise KeyError(capability_name)

            mcp_payload = {
                "server": parts[1],
                "tool": parts[2],
                "arguments": payload if isinstance(payload, dict) else {},
            }
            from runtime_v2.services.tool_executor import run as run_tool

            result = await run_tool("mcp", mcp_payload, run_id="tools-execute")

            # Map the ACTUAL run() contract (runtime_v2/services/tool_executor.py
            # run()): a DENY outcome or the approval-flow outcome (status
            # "confirmation_required" — no dispatch happened) both mean human
            # approval is required -> ApprovalRequiredError -> 403. A dispatched
            # result (ok True, or ok False carrying a tool-level error) is
            # returned as-is. run() never propagates a manager-level KeyError —
            # its dispatch folds that into an error envelope, and the
            # registration check above already turned unknown server/tool into
            # 404 before dispatch.
            if isinstance(result, dict) and (
                result.get("authorization") == "DENY"
                or result.get("status") == "confirmation_required"
            ):
                from swarm_os.exceptions import ApprovalRequiredError

                # D3-Gap1 (truthful denial audit): attach the run() outcome so
                # the route's denial audit can record the ACTUAL decision.
                # A policy DENY stays "denied"; a confirmation_required outcome
                # (no dispatch happened) is "approval_required". Without this,
                # the route's conservative fallback would relabel a hard DENY
                # as CONFIRM/approval_required in the audit trail.
                exc = ApprovalRequiredError(capability_name, mcp_payload)
                exc.audit = {
                    "decision": (
                        "denied"
                        if result.get("authorization") == "DENY"
                        else "approval_required"
                    ),
                    "policy": str(
                        result.get("authorization")
                        or result.get("policy")
                        or "CONFIRM"
                    ),
                }
                raise exc
            return result

        # Enforce approval policy
        if self.is_state_changing(capability_name, payload):
            approved = False
            for action in self.approved_actions:
                if (
                    action.get("tool") == capability_name
                    and action.get("payload") == payload
                ):
                    approved = True
                    self.approved_actions.remove(action)
                    break
            if not approved:
                from swarm_os.exceptions import ApprovalRequiredError

                raise ApprovalRequiredError(capability_name, payload)

        if capability_name not in self._active_tools:
            # Unknown/disabled capability = not found (KeyError maps to 404 in
            # the /tools/execute route). A 500 for a simple unknown name would
            # conceal the boundary between "does not exist" and "failed".
            raise KeyError(capability_name)

        # Audit Correction: cache_key must be passed through to tool executor loop explicitly!
        return await self.tool_executor.execute_tool(
            capability_name, payload, cache_key=cache_key
        )

    def get_tool_cache_size(self) -> int:
        return self.tool_executor.cache_size()

    def clear_tool_cache(self) -> None:
        self.tool_executor.clear_cache()
        logger.info("Cleared agent runtime tool cache")
