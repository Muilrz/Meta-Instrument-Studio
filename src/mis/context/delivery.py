"""Deliver a ContextPackage to the Runtime and check it after native compaction.

Where the package travels, and why (pinned DeerFlow source, summarization_middleware.py):
- the Copilot package goes into the run's user message. Native compaction keeps
  the latest genuine user message verbatim, while a long summary is shortened in
  the middle, so pinned facts must never depend on the summary alone;
- a Specialist package goes into its own assignment, which the completion policy
  turns into the isolated task prompt. It is never placed in the Lead message.

Not yet verified against a live Gateway.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from mis.context.builder import ContextPackage, check_fidelity, render_context
from mis.schemas.tasks import AgentTaskBrief


def check_package(package: ContextPackage, brief: AgentTaskBrief, role: str, run_id: str) -> None:
    """Reject a package built for another role, brief, baseline, project or run."""
    if (
        package.role != role
        or package.project_id != brief.project_id
        or package.brief_id != brief.id
        or package.baseline_version != brief.baseline_version
        or package.run_id != run_id
        or not package.content_sha256
    ):
        raise ValueError("context package does not match the assigned brief/run")


def lead_context(package: ContextPackage, brief: AgentTaskBrief, run_id: str) -> dict[str, Any]:
    """Message part for the Lead: structured summaries and references, no excerpts."""
    check_package(package, brief, "copilot", run_id)
    if any(ref.excerpt for ref in package.evidence):
        raise ValueError("Copilot context must not carry raw excerpts")
    return {
        "package_version": package.package_version,
        "content_sha256": package.content_sha256,
        "text": render_context(package),
    }


def specialist_context(package: ContextPackage, brief: AgentTaskBrief, run_id: str) -> str:
    """Text for ``AssignedTask.context``; only the brief's own role may receive it."""
    check_package(package, brief, brief.specialist, run_id)
    return render_context(package)


def _text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(
            part.get("text", "")
            for part in content
            if isinstance(part, dict) and isinstance(part.get("text"), str)
        )
    return ""


def state_text(values: Mapping[str, Any]) -> str:
    """What the model can still see from checkpoint state: messages plus summary."""
    messages = values.get("messages") or []
    parts = [_text(m.get("content")) for m in messages if isinstance(m, Mapping)]
    summary = values.get("summary_text")
    if isinstance(summary, str):
        parts.append(summary)
    # The Lead message is JSON, so its embedded context text is escaped there.
    return "\n".join(part.replace('\\"', '"') for part in parts)


def lost_facts(package: ContextPackage, values: Mapping[str, Any]) -> tuple[str, ...]:
    """Pinned facts absent from a state after native compaction; empty means kept."""
    return check_fidelity(package, state_text(values))
