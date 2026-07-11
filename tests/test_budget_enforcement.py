"""Tests for the budget enforcement system."""
import pytest
import asyncio
from runtime_v2.core.config import BudgetState, BudgetConfig
from runtime_v2.services.tool_executor import run, _make_dedupe_key
from runtime_v2.api.agent_service_v2 import AgentServiceV2


class TestBudgetConfig:
    def test_default_config_values(self):
        config = BudgetConfig()
        assert config.max_wall_clock_seconds == 180
        assert config.max_coordinator_turns == 4
        assert config.max_total_agent_delegations == 4
        assert config.max_total_tool_calls == 10
        assert config.max_filesystem_reads == 5
        assert config.max_filesystem_writes == 0
        assert config.max_web_search_calls == 3
        assert config.max_files_inspected == 5
        assert config.max_distinct_models == 1
        assert config.max_repair_attempts_per_action == 1


class TestBudgetState:
    def test_budget_creation(self):
        budget = BudgetState(run_id="test-123")
        assert budget.run_id == "test-123"
        assert budget.deadline > budget.start_time
        assert budget.limit_reached is None

    def test_can_delegate_within_limit(self):
        budget = BudgetState(run_id="test-123")
        budget.total_agent_delegations = 3
        budget.config.max_total_agent_delegations = 4
        can, limit = budget.can_delegate()
        assert can is True
        assert limit == ""

    def test_can_delegate_exceeded(self):
        budget = BudgetState(run_id="test-123")
        budget.total_agent_delegations = 4
        budget.config.max_total_agent_delegations = 4
        can, limit = budget.can_delegate()
        assert can is False
        assert limit == "max_total_agent_delegations"

    def test_can_make_tool_call_within_limit(self):
        budget = BudgetState(run_id="test-123")
        budget.total_tool_calls = 5
        budget.config.max_total_tool_calls = 10
        can, limit = budget.can_make_tool_call("web_search")
        assert can is True
        assert limit == ""

    def test_can_make_tool_call_filesystem_read_limit(self):
        budget = BudgetState(run_id="test-123")
        budget.filesystem_reads = 5
        budget.config.max_filesystem_reads = 5
        can, limit = budget.can_make_tool_call("filesystem")
        assert can is False
        assert limit == "max_filesystem_reads"

    def test_can_make_tool_call_web_search_limit(self):
        budget = BudgetState(run_id="test-123")
        budget.web_search_calls = 3
        budget.config.max_web_search_calls = 3
        can, limit = budget.can_make_tool_call("web_search")
        assert can is False
        assert limit == "max_web_search_calls"

    def test_pin_model_and_reuse(self):
        budget = BudgetState(run_id="test-123")
        budget.pin_model("qwen3:4b-instruct")
        assert budget.pinned_model == "qwen3:4b-instruct"
        assert "qwen3:4b-instruct" in budget.models_used

        # Same model should be allowed
        can, limit = budget.can_use_model("qwen3:4b-instruct")
        assert can is True

    def test_fallback_model_allowed_once(self):
        budget = BudgetState(run_id="test-123")
        budget.pin_model("qwen3:4b-instruct")
        
        # First fallback should be allowed
        can, limit = budget.can_use_model("different-model")
        assert can is True
        assert limit == ""

    def test_second_fallback_denied(self):
        budget = BudgetState(run_id="test-123")
        budget.pin_model("qwen3:4b-instruct")
        budget.fallback_used = True
        
        can, limit = budget.can_use_model("another-model")
        assert can is False
        assert limit == "max_distinct_models"

    def test_record_delegation(self):
        budget = BudgetState(run_id="test-123")
        budget.record_delegation()
        assert budget.total_agent_delegations == 1

    def test_record_tool_call(self):
        budget = BudgetState(run_id="test-123")
        budget.record_tool_call("filesystem")
        assert budget.total_tool_calls == 1
        assert budget.filesystem_reads == 1
        
        budget.record_tool_call("web_search")
        assert budget.total_tool_calls == 2
        assert budget.web_search_calls == 1
        assert budget.web_search_attempted is True

    def test_record_file_inspected(self):
        budget = BudgetState(run_id="test-123")
        budget.record_file_inspected("/path/to/file.py")
        assert budget.files_inspected == 1

    def test_tool_call_cache(self):
        budget = BudgetState(run_id="test-123")
        params = {"query": "test query"}
        result = {"ok": True, "result": "test result"}
        
        budget.cache_tool_result("web_search", params, result)
        cached = budget.get_cached_tool_result("web_search", params)
        assert cached == result

    def test_tool_call_cache_miss(self):
        budget = BudgetState(run_id="test-123")
        cached = budget.get_cached_tool_result("web_search", {"query": "different"})
        assert cached is None

    def test_exhaust_budget(self):
        budget = BudgetState(run_id="test-123")
        budget.exhaust("max_wall_clock_seconds", 180, 180, "tool_decision")
        assert budget.limit_reached == "max_wall_clock_seconds"
        assert budget.limit_details["limit"] == "max_wall_clock_seconds"
        assert budget.limit_details["current"] == 180
        assert budget.limit_details["limit_value"] == 180

    def test_get_exhaustion_reason(self):
        budget = BudgetState(run_id="test-123")
        assert budget.get_exhaustion_reason() is None
        
        budget.exhaust("max_total_tool_calls", 10, 10, "tool_call")
        assert budget.get_exhaustion_reason() == "max_total_tool_calls"

    def test_time_budget_exhausted(self):
        budget = BudgetState(run_id="test-123")
        budget.deadline = budget.start_time - 1  # Past deadline
        assert budget.get_exhaustion_reason() == "max_wall_clock_seconds"

    def test_requires_web_search(self):
        budget = BudgetState(run_id="test-123")
        assert budget.requires_web_search("search internet for latest updates") is True
        assert budget.requires_web_search("web research on current trends") is True
        assert budget.requires_web_search("latest version of python") is True
        assert budget.requires_web_search("current recommendations") is True
        assert budget.requires_web_search("recent improvements") is True
        assert budget.requires_web_search("analyze my codebase for bugs") is False

    def test_repair_attempts(self):
        budget = BudgetState(run_id="test-123")
        budget.config.max_repair_attempts_per_action = 2  # Allow 2 attempts
        count = budget.record_repair_attempt("researcher", "web_search")
        assert count == 1
        assert budget.can_retry_repair("researcher", "web_search") is True
        
        count = budget.record_repair_attempt("researcher", "web_search")
        assert count == 2
        assert budget.can_retry_repair("researcher", "web_search") is False


class TestDeduplication:
    def test_dedupe_key_filesystem(self):
        payload = {"operation": "read", "path": "/test/file.py"}
        key = _make_dedupe_key("filesystem", payload)
        assert key == "filesystem:read:/test/file.py"

    def test_dedupe_key_web_search(self):
        payload = {"query": "python latest version"}
        key = _make_dedupe_key("web_search", payload)
        assert key == "web_search:python latest version"

    def test_dedupe_key_semantic_search(self):
        payload = {"query": "async function", "limit": 5}
        key = _make_dedupe_key("semantic_search", payload)
        assert key == "semantic_search:async function"


class TestBudgetEnforcementInAgent:
    @pytest.mark.asyncio
    async def test_budget_delegation_limit(self):
        service = AgentServiceV2()
        budget = BudgetState(run_id="test-delegation")
        budget.config.max_total_agent_delegations = 2

        # First delegation should work
        budget.record_delegation()
        can, _ = budget.can_delegate()
        assert can is True

        # Second delegation should work (at limit, not exceeded)
        budget.record_delegation()
        can, _ = budget.can_delegate()
        # At limit, next check will fail (>= 2 means 2 is over limit)
        assert can is False

        # Third delegation attempt would be denied
        budget.record_delegation()
        can, _ = budget.can_delegate()
        assert can is False
        
        # Third should fail
        can, limit = budget.can_delegate()
        assert can is False
        assert limit == "max_total_agent_delegations"

    @pytest.mark.asyncio
    async def test_budget_filesystem_read_limit(self):
        service = AgentServiceV2()
        budget = BudgetState(run_id="test-fs")
        budget.config.max_filesystem_reads = 2
        
        budget.record_tool_call("filesystem")
        budget.record_tool_call("filesystem")
        
        can, limit = budget.can_make_tool_call("filesystem")
        assert can is False
        assert limit == "max_filesystem_reads"

    @pytest.mark.asyncio
    async def test_budget_web_search_limit(self):
        service = AgentServiceV2()
        budget = BudgetState(run_id="test-web")
        budget.config.max_web_search_calls = 2
        
        budget.record_tool_call("web_search")
        budget.record_tool_call("web_search")
        
        can, limit = budget.can_make_tool_call("web_search")
        assert can is False
        assert limit == "max_web_search_calls"

    @pytest.mark.asyncio
    async def test_budget_model_pinning(self):
        service = AgentServiceV2()
        budget = BudgetState(run_id="test-model")
        budget.config.max_distinct_models = 1
        
        budget.pin_model("qwen3:4b-instruct")
        
        # Same model allowed
        can, _ = budget.can_use_model("qwen3:4b-instruct")
        assert can is True
        
        # Different model allowed once (fallback)
        can, _ = budget.can_use_model("different-model")
        assert can is True
        
        # Second different model denied
        budget.fallback_used = True
        can, limit = budget.can_use_model("another-model")
        assert can is False
        assert limit == "max_distinct_models"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])