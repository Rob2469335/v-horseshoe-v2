"""Routes tool calls to MCP handlers."""
import logging
from pathlib import Path
from typing import Optional

import os
from runtime_v2.core.config import BudgetState

log = logging.getLogger(__name__)
_ROOT = Path(os.getenv("ZENITH_PROJECT_ROOT", Path(__file__).resolve().parent.parent.parent))

_mcp_manager = None
async def get_mcp_manager():
    global _mcp_manager
    if _mcp_manager is None:
        from swarm_os.lib.mcp.mcp_client import ExternalMCPClientManager
        _mcp_manager = ExternalMCPClientManager()
        await _mcp_manager.start()
    return _mcp_manager

def _make_dedupe_key(tool_name: str, payload: dict) -> str:
    if tool_name == "filesystem":
        path = payload.get("path", "")
        op = payload.get("operation", "")
        return f"filesystem:{op}:{path}"
    elif tool_name == "web_search":
        query = payload.get("query", "")
        return f"web_search:{query}"
    elif tool_name == "semantic_search":
        query = payload.get("query", "")
        return f"semantic_search:{query}"
    return f"{tool_name}:{str(sorted(payload.items()))[:200]}"

def _truncate_result(obj, limit: int = 2000):
    import json
    result_str = json.dumps(obj, ensure_ascii=False)
    if len(result_str) <= limit:
        return obj
    truncated = result_str[:limit] + "\n\n...[OUTPUT TRUNCATED]..."
    try:
        return json.loads(truncated)
    except Exception:
        return {"ok": True, "result": truncated, "truncated": True}

async def run(tool_name: str, payload: dict, budget: Optional[BudgetState] = None) -> dict:
    max_result_chars = budget.config.max_tool_result_chars if budget else 2000

    if budget:
        cached = budget.get_cached_tool_result(tool_name, payload)
        if cached is not None:
            log.info(f"Tool call deduplicated")
            return {"ok": True, "result": cached, "deduplicated": True}

    try:
        if tool_name == "filesystem":
            from swarm_os.lib.mcp.filesystem import filesystem_handler
            import asyncio
            try:
                result = await asyncio.wait_for(filesystem_handler(payload, _ROOT), timeout=30.0)
            except asyncio.TimeoutError:
                result = {"ok": False, "error": "Filesystem operation timed out."}
        elif tool_name == "web_search":
            from swarm_os.lib.mcp.web_search import web_search_handler
            import asyncio
            try:
                result = await asyncio.wait_for(web_search_handler(payload), timeout=30.0)
            except asyncio.TimeoutError:
                result = {"ok": False, "error": "Web search timed out."}
        elif tool_name == "semantic_search":
            from runtime_v2.services.semantic_search import semantic_search
            query = payload.get("query", "")
            limit = int(payload.get("limit", 5))
            import asyncio
            text_result = await asyncio.to_thread(semantic_search, query, limit)
            _search_failed = text_result.startswith("Error:") or text_result.startswith("No relevant")
            result = {"ok": not _search_failed, "result": text_result} if not _search_failed else {"ok": False, "error": text_result}
        elif tool_name == "remember":
            from runtime_v2.services.memory_core import remember_fact
            fact = payload.get("fact", "")
            category = payload.get("category", "general")
            import asyncio
            success = await asyncio.to_thread(remember_fact, fact, category)
            if success:
                result = {"ok": True, "result": f"Successfully remembered: {fact}"}
            else:
                result = {"ok": False, "error": "Failed to store memory in Qdrant."}
        elif tool_name == "sandbox_repl":
            from swarm_os.capabilities.sandbox_repl import SandboxReplHandler
            import asyncio
            try:
                result = await asyncio.wait_for(SandboxReplHandler().execute(payload), timeout=60.0)
            except asyncio.TimeoutError:
                result = {"ok": False, "error": "Execution timed out after 60 seconds."}
        elif tool_name == "vscode_automation":
            from swarm_os.capabilities.vscode_automation import VSCodeAutomationHandler
            import asyncio
            try:
                result = await asyncio.wait_for(VSCodeAutomationHandler(str(_ROOT)).execute(payload), timeout=30.0)
            except asyncio.TimeoutError:
                result = {"ok": False, "error": "VSCode automation timed out."}
        elif tool_name == "lsp":
            from swarm_os.capabilities.lsp_tool import LSPToolHandler
            import asyncio
            try:
                result = await asyncio.wait_for(LSPToolHandler().execute(payload), timeout=60.0)
                if "error" in result:
                    result = {"ok": False, "error": result["error"]}
                else:
                    result = {"ok": True, "result": result.get("result")}
            except asyncio.TimeoutError:
                result = {"ok": False, "error": "LSP operation timed out."}
        elif tool_name == "playwright":
            from swarm_os.lib.mcp.playwright import playwright_handler
            import asyncio
            try:
                result = await asyncio.wait_for(playwright_handler(payload), timeout=60.0)
            except asyncio.TimeoutError:
                result = {"ok": False, "error": "Playwright operation timed out."}
        elif tool_name == "mcp":
            import asyncio
            manager = await get_mcp_manager()
            server_name = payload.get("server")
            mcp_tool = payload.get("tool")
            arguments = payload.get("arguments", {})
            try:
                if not server_name or not mcp_tool:
                    result = {"ok": False, "error": "MCP action requires 'server' and 'tool' arguments."}
                else:
                    call_res = await asyncio.wait_for(manager.call_tool(server_name, mcp_tool, arguments), timeout=60.0)
                    if hasattr(call_res, "content"):
                        text_output = "\n".join([c.text for c in call_res.content if hasattr(c, "text")])
                        result = {"ok": True, "result": text_output}
                    else:
                        result = {"ok": True, "result": str(call_res)}
            except KeyError as e:
                result = {"ok": False, "error": str(e)}
            except asyncio.TimeoutError:
                result = {"ok": False, "error": "MCP operation timed out."}
            except Exception as e:
                result = {"ok": False, "error": f"MCP execution failed: {e}"}
        else:
            return {"ok": False, "error": f"Unknown tool: {tool_name}"}

        if isinstance(result, dict):
            result = _truncate_result(result, max_result_chars)

        if budget and result.get("ok", False):
            budget.cache_tool_result(tool_name, payload, result)

        return result
    except Exception as exc:
        log.exception("Tool %s failed", tool_name)
        return {"ok": False, "error": str(exc)}