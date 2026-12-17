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

__all__ = [
    "ContextBudgetError",
    "ContextPackage",
    "TokenBudget",
    "build_context",
    "check_fidelity",
    "estimate_tokens",
    "render_context",
]
