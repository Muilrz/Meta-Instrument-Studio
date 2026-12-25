"""MIS run event contract (agent_architecture.md 7.2) and Runtime event normalization.

The envelope is the product contract; DeerFlow event names and payloads are not.
Normalization is deliberately lossy: payloads carry summaries and business
references only, never raw cross-role context, tool arguments or credentials.

Authority rules:
- stream ``end`` / ``error`` only ask the caller to reconcile with ``get_run``;
  terminal events come from that authoritative status, never from the stream;
- ``artifact.created`` is emitted by MIS after the receiving boundary stores a
  draft, never inferred from an SSE ``values`` payload;
- ``human.required`` is emitted after MIS persists the UserQuestion.

Upstream shapes for ``messages`` and ``custom`` events follow the pinned DeerFlow
source (serialization.py, task_tool.py) and are not yet verified against a live
Gateway (P2 marker). ``task_*`` events carry no role: only ``task_started`` has a
description, which MIS completion policy sets to a fixed text, so the caller keeps
a task_id -> role map for the later events of the same task.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from typing import Any, Literal

from pydantic import Field, JsonValue

from mis.adapters.deerflow import RunEvent
from mis.schemas.base import Model, Text, now

SCHEMA_VERSION = 1
MAX_TEXT_CHARS = 4000
# Deltas are written in batches, not per model token. Boundaries depend only on
# the text, so replaying the same stream produces the same events.
BATCH_CHARS = 400
BATCH_SENTENCE_CHARS = 80
SENTENCE_ENDS = ("\n", "。", "！", "？", ". ", "! ", "? ")

EventType = Literal[
    "run.started",
    "run.updated",
    "task.updated",
    "message.delta",
    "artifact.created",
    "human.required",
    "run.completed",
    "run.failed",
    "run.cancelled",
]
TERMINAL_EVENTS = frozenset({"run.completed", "run.failed", "run.cancelled"})
RUN_STATUSES = ("queued", "running", "waiting_user", "completed", "failed", "cancelled", "unknown")
ROLES = ("lab", "research", "procurement")
TASK_STATES = {
    "task_started": "started",
    "task_running": "running",
    "task_completed": "completed",
    "task_failed": "failed",
    "task_timed_out": "failed",
    "task_cancelled": "cancelled",
}
RECONCILE = "reconcile"
# Exact descriptions written by mis.agents.completion_policy; free text from the
# Lead is never searched for role names.
TASK_DESCRIPTIONS = {
    f"MIS {word} {role}": role for word in ("assigned", "required") for role in ROLES
}


class EventDraft(Model):
    """An event before the log assigns its identity and sequence."""

    event_type: EventType
    task_id: Text | None = None
    payload: dict[str, JsonValue] = Field(default_factory=dict)
    refs: tuple[Text, ...] = ()
    source_key: Text | None = None
    occurred_at: datetime = Field(default_factory=now)


class RunEventEnvelope(Model):
    """Wire format for REST replay and SSE ``data``; ``sequence`` is the SSE id."""

    schema_version: Literal[1] = SCHEMA_VERSION
    event_id: Text
    sequence: int = Field(ge=1)
    event_type: EventType
    project_id: Text
    thread_id: Text
    run_id: Text
    task_id: Text | None = None
    trace_id: str | None = Field(default=None, pattern=r"^[0-9a-f]{32}$")
    occurred_at: datetime
    payload: dict[str, JsonValue] = Field(default_factory=dict)
    refs: tuple[Text, ...] = ()


def _role(value: Any) -> str:
    text = str(value or "").lower()
    matches = [role for role in ROLES if role in text]
    return matches[0] if len(matches) == 1 else "unknown"


def _message_text(data: Any) -> str | None:
    """Assistant text only; tool calls, tool results and human input are dropped."""
    chunk = data[0] if isinstance(data, list) and data else data
    if not isinstance(chunk, dict):
        return None
    if chunk.get("type") not in {"ai", "AIMessageChunk", "AIMessage"} or chunk.get("tool_calls"):
        return None
    if (chunk.get("additional_kwargs") or {}).get("hide_from_ui"):
        return None
    content = chunk.get("content")
    if isinstance(content, list):
        content = "".join(
            part.get("text", "")
            for part in content
            if isinstance(part, dict) and part.get("type") == "text"
        )
    if not isinstance(content, str) or not content:
        return None
    return content[:MAX_TEXT_CHARS]


def _source_key(event: RunEvent) -> str | None:
    """Upstream SSE ids dedupe replays; id-less events cannot be deduplicated safely."""
    if not event.event_id:
        return None
    body = json.dumps([event.raw.get("event", "message"), event.event_id], separators=(",", ":"))
    return "deerflow:" + hashlib.sha256(body.encode("utf-8")).hexdigest()


def _task_role(data: dict, task_id: str | None, roles: dict[str, str]) -> str:
    role = TASK_DESCRIPTIONS.get(str(data.get("description") or "").strip())
    if role is None:
        role = _role(data.get("subagent_type"))
    if task_id is None:
        return role
    if role == "unknown":
        return roles.get(task_id, role)
    roles[task_id] = role
    return role


def normalize_runtime_event(
    event: RunEvent, roles: dict[str, str] | None = None
) -> EventDraft | Literal["reconcile"] | None:
    """Map one upstream event to an MIS draft, a reconcile request, or nothing.

    ``roles`` is the caller's per-run task_id -> role memory; it is updated here.
    """
    name = event.raw.get("event", "message")
    if name in {"end", "error"}:
        return RECONCILE
    if name in {"messages", "messages-tuple", "messages/partial"}:
        text = _message_text(event.data)
        if text is None:
            return None
        return EventDraft(
            event_type="message.delta", payload={"text": text}, source_key=_source_key(event)
        )
    if name == "custom" and isinstance(event.data, dict):
        state = TASK_STATES.get(str(event.data.get("type", "")))
        if state is None:
            return None
        task = event.data.get("task_id")
        task_id = str(task) if isinstance(task, str | int) and str(task).strip() else None
        role = _task_role(event.data, task_id, roles if roles is not None else {})
        return EventDraft(
            event_type="task.updated",
            task_id=task_id,
            payload={"state": state, "role": role},
            source_key=_source_key(event),
        )
    # metadata, values, updates, debug and unknown events stay internal.
    return None


def _message_id(event: RunEvent) -> str | None:
    chunk = event.data[0] if isinstance(event.data, list) and event.data else event.data
    return chunk.get("id") if isinstance(chunk, dict) else None


class DeltaBatcher:
    """Joins the token chunks of one assistant message into fewer events.

    ``seen`` outlives one stream: chunks already written are skipped when the
    upstream replays them, even if its buffer now starts later than before.
    """

    def __init__(self, seen: set[str]):
        self._seen = seen
        self._chunks: list[EventDraft] = []
        self._message: str | None = None
        self._size = 0

    def add(self, event: RunEvent, draft: EventDraft) -> list[EventDraft]:
        """Drafts ready to be written, in upstream order."""
        if draft.event_type != "message.delta":
            return [*self.flush(), draft]
        if draft.source_key is not None and draft.source_key in self._seen:
            return []
        text, message = str(draft.payload["text"]), _message_id(event)
        ready = []
        if message != self._message or self._size + len(text) > MAX_TEXT_CHARS:
            ready = self.flush()
        self._message = message
        self._chunks.append(draft)
        self._size += len(text)
        if self._size >= BATCH_CHARS or (
            self._size >= BATCH_SENTENCE_CHARS and text.endswith(SENTENCE_ENDS)
        ):
            ready += self.flush()
        return ready

    def flush(self) -> list[EventDraft]:
        chunks, self._chunks, self._size = self._chunks, [], 0
        if not chunks:
            return []
        keys = [chunk.source_key for chunk in chunks]
        key = None
        if None not in keys:
            self._seen.update(keys)
            digest = hashlib.sha256("\n".join(keys).encode("utf-8")).hexdigest()
            key = "deerflow:batch:" + digest
        text = "".join(str(chunk.payload["text"]) for chunk in chunks)
        return [chunks[0].model_copy(update={"payload": {"text": text}, "source_key": key})]


def run_started(run_id: str) -> EventDraft:
    return EventDraft(event_type="run.started", refs=(run_id,), source_key=f"mis:{run_id}:started")


def run_status(run_id: str, status: str) -> EventDraft:
    """Authoritative status from reconciliation; terminal states get terminal events."""
    if status not in RUN_STATUSES:
        raise ValueError("unknown MIS run status")
    terminal = {"completed": "run.completed", "failed": "run.failed", "cancelled": "run.cancelled"}
    if status in terminal:
        return EventDraft(
            event_type=terminal[status],
            payload={"status": status},
            source_key=f"mis:{run_id}:terminal",
        )
    return EventDraft(event_type="run.updated", payload={"status": status})


def artifact_created(artifact_id: str, role: str, task_id: str | None = None) -> EventDraft:
    return EventDraft(
        event_type="artifact.created",
        task_id=task_id,
        payload={"role": _role(role), "status": "draft"},
        refs=(artifact_id,),
        source_key=f"mis:artifact:{artifact_id}",
    )


def human_required(question_id: str, question: str, options: tuple[str, ...]) -> EventDraft:
    return EventDraft(
        event_type="human.required",
        payload={"question": question[:MAX_TEXT_CHARS], "options": list(options)},
        refs=(question_id,),
        source_key=f"mis:question:{question_id}",
    )
