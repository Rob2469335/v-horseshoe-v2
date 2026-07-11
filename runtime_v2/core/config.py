from dataclasses import dataclass, field
from typing import Optional
import os


def _parse_env_int(name: str, default: int) -> int:
    val = os.getenv(name)
    if val is None:
        return default
    try:
        return int(val)
    except ValueError:
        return default


def _parse_env_float(name: str, default: float) -> float:
    val = os.getenv(name)
    if val is None:
        return default
    try:
        return float(val)
    except ValueError:
        return default


@dataclass
class BudgetConfig:
    max_wall_clock_seconds: int = field(default_factory=lambda: _parse_env_int("VHS_BUDGET_MAX_WALL_CLOCK", 180))
    max_coordinator_turns: int = field(default_factory=lambda: _parse_env_int("VHS_BUDGET_MAX_COORDINATOR_TURNS", 4))
    max_total_agent_delegations: int = field(default_factory=lambda: _parse_env_int("VHS_BUDGET_MAX_DELEGATIONS", 4))
    max_total_tool_calls: int = field(default_factory=lambda: _parse_env_int("VHS_BUDGET_MAX_TOOL_CALLS", 10))
    max_filesystem_reads: int = field(default_factory=lambda: _parse_env_int("VHS_BUDGET_MAX_FS_READS", 5))
    max_filesystem_writes: int = field(default_factory=lambda: _parse_env_int("VHS_BUDGET_MAX_FS_WRITES", 0))
    max_web_search_calls: int = field(default_factory=lambda: _parse_env_int("VHS_BUDGET_MAX_WEB_SEARCHES", 3))
    max_files_inspected: int = field(default_factory=lambda: _parse_env_int("VHS_BUDGET_MAX_FILES_INSPECTED", 5))
    max_distinct_models: int = field(default_factory=lambda: _parse_env_int("VHS_BUDGET_MAX_MODELS", 1))
    max_tool_result_chars: int = field(default_factory=lambda: _parse_env_int("VHS_BUDGET_MAX_TOOL_RESULT_CHARS", 2000))
    max_context_chars: int = field(default_factory=lambda: _parse_env_int("VHS_BUDGET_MAX_CONTEXT_CHARS", 8000))
    max_repair_attempts_per_action: int = field(default_factory=lambda: _parse_env_int("VHS_BUDGET_MAX_REPAIR_ATTEMPTS", 1))


@dataclass
class BudgetState:
    config: BudgetConfig = field(default_factory=BudgetConfig)
    run_id: Optional[str] = None
    start_time: float = field(default_factory=lambda: __import__('time').monotonic())
    deadline: float = field(default=0.0, init=False)
    total_agent_delegations: int = 0
    total_tool_calls: int = 0
    filesystem_reads: int = 0
    filesystem_writes: int = 0
    web_search_calls: int = 0
    tool_decision_turns: int = 0
    files_inspected: int = 0
    models_used: list = field(default_factory=list)
    pinned_model: Optional[str] = None
    fallback_used: bool = False
    fallback_reason: Optional[str] = None
    limit_reached: Optional[str] = None
    limit_details: dict = field(default_factory=dict)
    tool_call_cache: dict = field(default_factory=dict)
    repair_attempts: dict = field(default_factory=dict)
    web_search_required: bool = False
    web_search_attempted: bool = False

    def __post_init__(self):
        self.deadline = self.start_time + self.config.max_wall_clock_seconds

    def check_time_budget(self) -> bool:
        import time
        return time.monotonic() < self.deadline

    def elapsed_seconds(self) -> float:
        import time
        return time.monotonic() - self.start_time

    def can_delegate(self) -> tuple[bool, str]:
        if self.total_agent_delegations >= self.config.max_total_agent_delegations:
            return False, "max_total_agent_delegations"
        return True, ""

    def can_make_tool_call(self, tool_name: str) -> tuple[bool, str]:
        if self.total_tool_calls >= self.config.max_total_tool_calls:
            return False, "max_total_tool_calls"
        if tool_name == "filesystem":
            if self.filesystem_reads >= self.config.max_filesystem_reads:
                return False, "max_filesystem_reads"
        if tool_name == "web_search":
            if self.web_search_calls >= self.config.max_web_search_calls:
                return False, "max_web_search_calls"
        return True, ""

    def can_use_model(self, model: str) -> tuple[bool, str]:
        if self.pinned_model is None:
            return True, ""
        if model == self.pinned_model:
            return True, ""
        if self.fallback_used:
            return False, "max_distinct_models"
        return True, ""

    def pin_model(self, model: str) -> None:
        if self.pinned_model is None:
            self.pinned_model = model
        if model not in self.models_used:
            self.models_used.append(model)

    def record_delegation(self) -> None:
        self.total_agent_delegations += 1

    def record_tool_call(self, tool_name: str) -> None:
        self.total_tool_calls += 1
        if tool_name == "filesystem":
            self.filesystem_reads += 1
        elif tool_name == "web_search":
            self.web_search_calls += 1
            self.web_search_attempted = True

    def record_file_inspected(self, path: str) -> None:
        self.files_inspected += 1

    def record_tool_decision_turn(self) -> None:
        self.tool_decision_turns += 1

    def get_cached_tool_result(self, tool_name: str, params: dict) -> Optional[dict]:
        key = f"{tool_name}:{str(sorted(params.items()))}"
        return self.tool_call_cache.get(key)

    def cache_tool_result(self, tool_name: str, params: dict, result: dict) -> None:
        key = f"{tool_name}:{str(sorted(params.items()))}"
        self.tool_call_cache[key] = result

    def record_repair_attempt(self, agent_id: str, action: str) -> int:
        key = f"{agent_id}:{action}"
        count = self.repair_attempts.get(key, 0) + 1
        self.repair_attempts[key] = count
        return count

    def can_retry_repair(self, agent_id: str, action: str) -> bool:
        key = f"{agent_id}:{action}"
        return self.repair_attempts.get(key, 0) < self.config.max_repair_attempts_per_action

    def exhaust(self, limit_name: str, current: int, limit: int, requested_action: str) -> None:
        self.limit_reached = limit_name
        self.limit_details = {
            "limit": limit_name,
            "current": current,
            "limit_value": limit,
            "requested_action": requested_action,
            "elapsed_seconds": self.elapsed_seconds(),
            "run_id": self.run_id,
        }

    def get_exhaustion_reason(self) -> Optional[str]:
        if self.limit_reached:
            return self.limit_reached
        if not self.check_time_budget():
            return "max_wall_clock_seconds"
        return None

    def record_model(self, model: str) -> None:
        if self.pinned_model is None:
            self.pin_model(model)
        if model not in self.models_used:
            self.models_used.append(model)

    def requires_web_search(self, task: str) -> bool:
        task_lower = task.lower()
        triggers = [
            "search internet", "web research", "web search", "latest", "upgrades",
            "current recommendations", "recent improvements", "search the web",
            "internet research", "look up", "find online", "current version",
            "latest version", "new features", "recent changes", "what's new"
        ]
        return any(t in task_lower for t in triggers)

    def to_dict(self) -> dict:
        return {
            "run_id": self.run_id,
            "elapsed_seconds": self.elapsed_seconds(),
            "limit_reached": self.limit_reached,
            "limit_details": self.limit_details,
            "budget": {
                "max_wall_clock_seconds": self.config.max_wall_clock_seconds,
                "max_coordinator_turns": self.config.max_coordinator_turns,
                "max_total_agent_delegations": self.config.max_total_agent_delegations,
                "max_total_tool_calls": self.config.max_total_tool_calls,
                "max_filesystem_reads": self.config.max_filesystem_reads,
                "max_filesystem_writes": self.config.max_filesystem_writes,
                "max_web_search_calls": self.config.max_web_search_calls,
                "max_files_inspected": self.config.max_files_inspected,
                "max_distinct_models": self.config.max_distinct_models,
            },
            "usage": {
                "total_agent_delegations": self.total_agent_delegations,
                "total_tool_calls": self.total_tool_calls,
                "filesystem_reads": self.filesystem_reads,
                "filesystem_writes": self.filesystem_writes,
                "web_search_calls": self.web_search_calls,
                "tool_decision_turns": self.tool_decision_turns,
                "files_inspected": self.files_inspected,
                "models_used": self.models_used,
                "pinned_model": self.pinned_model,
                "fallback_used": self.fallback_used,
                "fallback_reason": self.fallback_reason,
            }
        }


@dataclass
class AppConfig:
    env: str = "dev"
    step_limit: int = 2
    default_model: str = ""
    default_provider: str = ""
    enable_telemetry: bool = False
    budget: BudgetConfig = field(default_factory=BudgetConfig)
