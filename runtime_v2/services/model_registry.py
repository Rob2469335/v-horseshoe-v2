import json
from pathlib import Path
from typing import Tuple, Optional
from runtime_v2.core.config import BudgetState

OLLAMA_URL = "http://127.0.0.1:11434/api/chat"

AGENT_MODELS: dict[str, Tuple[str, str]] = {
    "coordinator": ("danielsheep/Qwen3-Coder-30B-A3B-Instruct-1M-Unsloth:UD-IQ3_XXS", "ollama"),
    "planner": ("danielsheep/Qwen3-Coder-30B-A3B-Instruct-1M-Unsloth:UD-IQ3_XXS", "ollama"),
    "researcher": ("danielsheep/Qwen3-Coder-30B-A3B-Instruct-1M-Unsloth:UD-IQ3_XXS", "ollama"),
    "executor": ("danielsheep/Qwen3-Coder-30B-A3B-Instruct-1M-Unsloth:UD-IQ3_XXS", "ollama"),
    "coder": ("danielsheep/Qwen3-Coder-30B-A3B-Instruct-1M-Unsloth:UD-IQ3_XXS", "ollama"),
    "tool-runner": ("danielsheep/Qwen3-Coder-30B-A3B-Instruct-1M-Unsloth:UD-IQ3_XXS", "ollama"),
    "reviewer": ("danielsheep/Qwen3-Coder-30B-A3B-Instruct-1M-Unsloth:UD-IQ3_XXS", "ollama"),
    "debugger": ("danielsheep/Qwen3-Coder-30B-A3B-Instruct-1M-Unsloth:UD-IQ3_XXS", "ollama"),
}

CONFIG_FILE = Path(__file__).parent.parent.parent / "config" / "agent_models.json"

def load_overrides():
    if CONFIG_FILE.exists():
        try:
            overrides = json.loads(CONFIG_FILE.read_text())
            for k, v in overrides.items():
                if isinstance(v, list) and len(v) == 2:
                    AGENT_MODELS[k] = (v[0], v[1])
        except Exception:
            pass

load_overrides()

def save_overrides():
    CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(json.dumps(AGENT_MODELS, indent=2))

def update_model_mapping(new_mapping: dict[str, str]):
    """Update AGENT_MODELS dynamically and persist to disk.
    new_mapping is expected to be {agent_id: model_name}.
    We assume backend is 'ollama' for all auto-assigned local models.
    """
    for agent_id, model_name in new_mapping.items():
        if agent_id in AGENT_MODELS:
            AGENT_MODELS[agent_id] = (model_name, "ollama")
    save_overrides()

def get_model(agent_id: str, budget: Optional[BudgetState] = None) -> Tuple[str, str]:
    """Get model for agent, respecting budget pinning if provided."""
    model, backend = AGENT_MODELS.get(agent_id, ("qwen3:8b-q4_K_M", "ollama"))
    if budget and budget.pinned_model:
        return budget.pinned_model, backend
    return model, backend

def pin_model_for_request(budget: BudgetState, model: str) -> None:
    """Pin a model for the duration of a request."""
    budget.pin_model(model)

def record_model_used(budget: BudgetState, model: str) -> None:
    """Record that a model was used in this request."""
    if budget.pinned_model is None:
        budget.pin_model(model)
    if model not in budget.models_used:
        budget.models_used.append(model)

def try_fallback_model(budget: BudgetState, fallback_model: str, reason: str) -> Tuple[str, str]:
    """Try to use a fallback model. Returns (model, backend) or raises if not allowed."""
    if budget.fallback_used:
        raise RuntimeError(f"Fallback already used: {budget.fallback_reason}")
    can_use, limit = budget.can_use_model(fallback_model)
    if not can_use:
        raise RuntimeError(f"Cannot use fallback model: {limit}")
    budget.fallback_used = True
    budget.fallback_reason = reason
    budget.pin_model(fallback_model)
    return fallback_model, "ollama"

PREDICTIVE_TOPOLOGY: dict[str, str] = {
    "coordinator": "planner",
    "planner": "researcher",
    "researcher": "executor",
    "executor": "coder",
    "coder": "tool-runner",
    "tool-runner": "reviewer",
    "reviewer": "debugger",
    "debugger": "tool-runner",
}

def get_predicted_next_model(current_agent_id: str, budget: Optional[BudgetState] = None) -> str:
    next_agent = PREDICTIVE_TOPOLOGY.get(current_agent_id)
    if not next_agent:
        return ""
    model, backend = get_model(next_agent, budget)
    return model if backend == "ollama" else ""