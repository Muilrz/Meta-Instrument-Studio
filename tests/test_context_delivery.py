"""ContextPackage in the submission path and fidelity after compaction (offline)."""

import json
from contextlib import nullcontext
from decimal import Decimal
from unittest.mock import Mock

import httpx
import pytest

from mis.adapters.deerflow import DeerFlowClient, ThreadBinding
from mis.adapters.task_bridge import start_task_run
from mis.adapters.task_store import CallBudget, CommandRecord, IntentReceipt
from mis.adapters.task_submission import DurableTaskSubmission
from mis.agents.completion import AssignedTask
from mis.agents.completion_policy import assignment_prompt, load_raw_assignments
from mis.bff.runtime import DeerFlowRunGateway
from mis.context import (
    ContextBudgetError,
    TokenBudget,
    build_context,
    lost_facts,
    render_context,
    specialist_context,
)
from mis.schemas.tasks import TaskBudget
from tests.test_context_builder import BIG, world  # noqa: F401

BUDGET = CallBudget(7, 98192, 1024, Decimal("0.07"))


def handler_for(brief, posts):
    metadata = {
        "mis_project_id": brief.project_id,
        "mis_task_id": brief.id,
        "mis_thread_id": "mt",
    }

    def handler(request):
        if request.method == "GET":
            return httpx.Response(200, json={"thread_id": "dt", "metadata": metadata})
        body = json.loads(request.content)
        posts.append(body)
        return httpx.Response(
            200,
            json={
                "thread_id": "dt",
                "run_id": "dr",
                "status": "pending",
                "metadata": body["metadata"],
            },
        )

    return handler


def client_for(brief, posts):
    transport = httpx.MockTransport(handler_for(brief, posts))
    return DeerFlowClient("https://gateway.invalid", transport=transport)


def lead_package(reader, brief, run_id="mr"):
    return build_context(reader, brief.project_id, "copilot", brief, BIG, run_id=run_id)


def test_lead_message_carries_pinned_facts_but_no_raw_excerpts(world):  # noqa: F811
    reader, _, lab, *_ = world
    package, posts = lead_package(reader, lab), []
    with client_for(lab, posts) as client:
        start_task_run(
            client,
            lab,
            ThreadBinding(lab.project_id, lab.id, "mt", "dt"),
            "mr",
            idempotency_key="c",
            context=package,
        )
    text = posts[0]["input"]["messages"][0]["content"]
    sent = json.loads(text)
    assert sent["mis_context"]["content_sha256"] == package.content_sha256
    assert sent["mis_context"]["text"] == render_context(package)
    assert "SECRET" not in text
    assert lost_facts(package, {"messages": [{"type": "human", "content": text}]}) == ()


@pytest.mark.parametrize("wrong", ["role", "brief", "run"])
def test_mismatched_package_is_rejected_before_network(world, wrong):  # noqa: F811
    reader, _, lab, procurement, *_ = world
    package = {
        "role": lambda: build_context(reader, lab.project_id, "lab", lab, BIG, run_id="mr"),
        "brief": lambda: lead_package(reader, procurement),
        "run": lambda: lead_package(reader, lab, "other"),
    }[wrong]()
    client = Mock(spec=DeerFlowClient)
    with pytest.raises(ValueError, match="context package"):
        start_task_run(
            client,
            lab,
            ThreadBinding(lab.project_id, lab.id, "mt", "dt"),
            "mr",
            idempotency_key="c",
            context=package,
        )
    assert client.mock_calls == []


def submit(brief, context):
    intents, store = [], Mock()

    def begin(intent):
        intents.append(intent)
        return IntentReceipt(False, CommandRecord(intent, "intent"))

    store.begin_intent.side_effect = begin
    engine = Mock()
    engine.begin.side_effect = lambda: nullcontext(None)
    DurableTaskSubmission(engine, store_factory=lambda c: store).submit(
        Mock(spec=DeerFlowClient),
        brief,
        ThreadBinding(brief.project_id, brief.id, "mt", "dt"),
        "mr",
        idempotency_key="c",
        config_sha256="a" * 64,
        budget=BUDGET,
        context=context,
    )
    return intents[0]


def test_command_fingerprint_covers_the_context_package(world):  # noqa: F811
    reader, _, lab, *_ = world
    package = lead_package(reader, lab)
    plain, with_context = submit(lab, None), submit(lab, package)
    assert plain.brief_sha256 == with_context.brief_sha256
    assert plain != with_context
    assert submit(lab, package) == with_context


def test_gateway_builds_context_before_any_request(world):  # noqa: F811
    reader, _, lab, *_ = world
    tiny = TokenBudget(context_limit=30, output_reserve=1, fixed_instructions=1)
    client = Mock(spec=DeerFlowClient)
    gateway = DeerFlowRunGateway(
        client,
        Mock(),
        config_sha256="a" * 64,
        budget=BUDGET,
        context_factory=lambda brief, run_id: build_context(
            reader, brief.project_id, "copilot", brief, tiny, run_id=run_id
        ),
    )
    with pytest.raises(ContextBudgetError):
        gateway.start(lab, "mr")
    assert client.mock_calls == []


def test_specialist_context_reaches_only_its_own_assignment(world):  # noqa: F811
    reader, _, lab, procurement, lab_evidence, _ = world
    own = build_context(reader, lab.project_id, "lab", lab, BIG, run_id="mr")
    brief = lab.model_copy(update={"budget": TaskBudget(model_calls=1)})
    text = specialist_context(own, brief, "mr")
    assigned = AssignedTask(brief, (lab_evidence,), text)
    assert AssignedTask.load(assigned.dump()) == assigned
    prompt = json.loads(assignment_prompt(assigned.dump()))
    assert "LAB-SECRET" in prompt["context"]
    assert "PROC" not in prompt["context"]
    with pytest.raises(ValueError):
        specialist_context(own, procurement, "mr")
    # Assignments without a package keep the verified P2 shape.
    assert "context" not in AssignedTask(brief, (lab_evidence,)).dump()


def test_manifest_rejects_non_text_context(world):  # noqa: F811
    _, _, lab, _, lab_evidence, _ = world
    brief = lab.model_copy(update={"budget": TaskBudget(model_calls=1)})
    value = {**AssignedTask(brief, (lab_evidence,)).dump(), "context": {"other": "role"}}
    with pytest.raises(ValueError, match="rendered text"):
        load_raw_assignments([value, value, value])


def test_facts_survive_when_the_user_message_is_kept_and_loss_is_named(world):  # noqa: F811
    reader, _, lab, *_ = world
    package = lead_package(reader, lab)
    message = {"type": "human", "content": json.dumps({"mis_context": render_context(package)})}
    # Shape after native compaction: latest user message verbatim plus summary_text.
    assert lost_facts(package, {"messages": [message], "summary_text": "short"}) == ()
    # A summary alone does not carry the pinned facts, so the loss must be visible.
    lost = lost_facts(package, {"messages": [], "summary_text": "Laser needs 450 mW (R04)"})
    assert "450" not in lost and "R04" not in lost
    assert set(e.evidence_id for e in package.evidence) <= set(lost)
    parts = [{"type": "text", "text": render_context(package)}]
    assert lost_facts(package, {"messages": [{"content": parts}]}) == ()
