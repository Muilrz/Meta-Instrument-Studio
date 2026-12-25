import json

import pytest
from pydantic import ValidationError

from mis.adapters.deerflow import RunBinding, RunEvent, ThreadBinding
from mis.bff.events import (
    MAX_TEXT_CHARS,
    RECONCILE,
    RunEventEnvelope,
    artifact_created,
    human_required,
    normalize_runtime_event,
    run_started,
    run_status,
)

BINDING = RunBinding(ThreadBinding("prj", "task", "thr", "dt"), "run-1", "dr")


def event(name, data, event_id=None):
    raw = {"event": name, "data": json.dumps(data)}
    if event_id:
        raw["id"] = event_id
    return RunEvent(BINDING, "runtime.event", event_id, data, raw)


@pytest.mark.parametrize("name", ["end", "error"])
def test_stream_end_and_error_only_request_reconciliation(name):
    assert normalize_runtime_event(event(name, {"message": "private"})) == RECONCILE


@pytest.mark.parametrize("name", ["metadata", "values", "updates", "debug", "unknown"])
def test_internal_state_events_are_not_forwarded(name):
    assert normalize_runtime_event(event(name, {"messages": ["secret context"]})) is None


def test_assistant_text_becomes_bounded_message_delta():
    data = [{"type": "AIMessageChunk", "content": "x" * (MAX_TEXT_CHARS + 10)}, {"node": "a"}]
    draft = normalize_runtime_event(event("messages", data, "7"))
    assert draft.event_type == "message.delta"
    assert draft.payload == {"text": "x" * MAX_TEXT_CHARS}
    assert draft.source_key.startswith("deerflow:")


def test_text_parts_are_joined_and_other_parts_dropped():
    data = [{"type": "ai", "content": [{"type": "text", "text": "a"}, {"type": "image"}]}]
    assert normalize_runtime_event(event("messages-tuple", data)).payload == {"text": "a"}


@pytest.mark.parametrize(
    "chunk",
    [
        {"type": "tool", "content": "tool result with private data"},
        {"type": "human", "content": "brief text"},
        {"type": "ai", "content": "", "tool_calls": []},
        {"type": "ai", "content": "calling", "tool_calls": [{"name": "task"}]},
        "not a message",
    ],
)
def test_non_assistant_or_tool_messages_are_dropped(chunk):
    assert normalize_runtime_event(event("messages", [chunk, {}])) is None


def test_task_custom_event_keeps_state_and_role_only():
    data = {
        "type": "task_completed",
        "task_id": "call_1",
        "subagent_type": "procurement-specialist",
        "result": "private specialist output",
        "description": "brief",
    }
    draft = normalize_runtime_event(event("custom", data, "9"))
    assert draft.event_type == "task.updated"
    assert draft.task_id == "call_1"
    assert draft.payload == {"state": "completed", "role": "procurement"}


def test_unknown_custom_events_and_ambiguous_roles():
    assert normalize_runtime_event(event("custom", {"type": "other"})) is None
    draft = normalize_runtime_event(event("custom", {"type": "task_started", "subagent_type": 3}))
    assert draft.payload["role"] == "unknown" and draft.task_id is None


def test_role_comes_from_the_fixed_description_and_follows_the_task_id():
    # Shapes copied from the pinned task_tool.py: no event carries subagent_type.
    roles = {}
    started = {"type": "task_started", "task_id": "c1", "description": "MIS assigned lab"}
    repaired = {"type": "task_started", "task_id": "c2", "description": "MIS required research"}
    free = {"type": "task_started", "task_id": "c3", "description": "compare lab offers"}
    seen = [
        normalize_runtime_event(event("custom", data), roles).payload["role"]
        for data in (
            started,
            repaired,
            free,
            {"type": "task_running", "task_id": "c1", "message": {}, "usage": None},
            {"type": "task_completed", "task_id": "c2", "result": "private"},
            {"type": "task_timed_out", "task_id": "c3", "error": "x"},
        )
    ]
    assert seen == ["lab", "research", "unknown", "lab", "research", "unknown"]


def test_hidden_upstream_messages_are_not_forwarded():
    chunk = {"type": "ai", "content": "internal", "additional_kwargs": {"hide_from_ui": True}}
    assert normalize_runtime_event(event("messages", [chunk, {}])) is None


def test_source_key_is_stable_and_absent_without_upstream_id():
    data = [{"type": "ai", "content": "a"}]
    first = normalize_runtime_event(event("messages", data, "5"))
    again = normalize_runtime_event(event("messages", data, "5"))
    other = normalize_runtime_event(event("messages", data, "6"))
    assert first.source_key == again.source_key != other.source_key
    assert normalize_runtime_event(event("messages", data)).source_key is None


def test_mis_events_have_terminal_and_idempotency_keys():
    assert run_started("run-1").source_key == "mis:run-1:started"
    assert run_status("run-1", "running").event_type == "run.updated"
    assert run_status("run-1", "running").source_key is None
    for status, kind in [
        ("completed", "run.completed"),
        ("failed", "run.failed"),
        ("cancelled", "run.cancelled"),
    ]:
        draft = run_status("run-1", status)
        assert draft.event_type == kind and draft.source_key == "mis:run-1:terminal"
    with pytest.raises(ValueError):
        run_status("run-1", "success")


def test_business_reference_events():
    art = artifact_created("art_1", "lab")
    assert art.refs == ("art_1",) and art.payload == {"role": "lab", "status": "draft"}
    question = human_required("que_1", "Which laser?", ("A", "B"))
    assert question.payload == {"question": "Which laser?", "options": ["A", "B"]}
    assert question.source_key == "mis:question:que_1"


def test_envelope_contract():
    draft = run_started("run-1")
    envelope = RunEventEnvelope(
        event_id="evt_1",
        sequence=1,
        event_type=draft.event_type,
        project_id="prj",
        thread_id="thr",
        run_id="run-1",
        trace_id="0" * 32,
        occurred_at=draft.occurred_at,
    )
    body = envelope.model_dump(mode="json")
    assert body["schema_version"] == 1 and body["task_id"] is None
    with pytest.raises(ValidationError):
        RunEventEnvelope.model_validate({**body, "sequence": 0})
    with pytest.raises(ValidationError):
        RunEventEnvelope.model_validate({**body, "event_type": "values"})
    with pytest.raises(ValidationError):
        RunEventEnvelope.model_validate({**body, "trace_id": "not-hex"})
