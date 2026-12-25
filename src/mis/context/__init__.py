"""MIS Context Builder (Business Context Assembler), agent_architecture.md 3.1–3.3."""

from mis.context.builder import (
    ContextBudgetError,
    ContextPackage,
    TokenBudget,
    build_context,
    check_fidelity,
    estimate_tokens,
    render_context,
)
from mis.context.delivery import lead_context, lost_facts, specialist_context

__all__ = [
    "ContextBudgetError",
    "ContextPackage",
    "TokenBudget",
    "build_context",
    "check_fidelity",
    "estimate_tokens",
    "lead_context",
    "lost_facts",
    "render_context",
    "specialist_context",
]
