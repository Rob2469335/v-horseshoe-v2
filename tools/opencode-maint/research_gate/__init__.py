"""Research-first gate: deterministic, fail-closed PLAN->VERIFIED journal chain."""

from .research_gate import (  # noqa: F401
    STATE_MACHINE,
    TERMINAL_PHASE,
    transition,
    verify_chain,
    main,
)