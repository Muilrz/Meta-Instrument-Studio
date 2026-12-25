"""DeerFlowRunGateway mapping with stubbed ledger/engine and MockTransport.

The real ledger needs the approved mis_integration schema; here only the
gateway's own decisions are checked. Live Gateway wiring stays unverified.
"""

from contextlib import nullcontext
from decimal import Decimal

import httpx
import pytest

from mis.adapters.deerflow import DeerFlowClient, ThreadBinding
from mis.adapters.task_store import CallBudget, CommandIntent, CommandRecord, IntentReceipt
from mis.bff.runs import RunRecord
from mis.bff.runtime import DeerFlowRunGateway
from mis.schemas.evidence import Evidence
from mis.schemas.provenance import RunRef
from mis.schemas.questions import UserQuestion

PROJECT = "prj_01JZ0000000000000000000000"
THREAD = ThreadBinding(PROJECT, "brf_1", "thr-brf_1", "dt1")
BUDGET = CallBudget(7, 1000, 100, Decimal("0.01"))
RECORD = RunRecord(PROJECT, "run_1", "thr-brf_1", "brf_1")


def command(run_id="run_1", state="bound", upstream="dr1", runtime="running"):
    intent = CommandIntent(
        THREAD, run_id, f"mis:{run_id}", "a" * 64, 1, "lab", "b" * 64, "c" * 64, BUDGET
    )
    return CommandRecord(intent, state, upstream, runtime)


class FakeStore:
    def __init__(self, commands):
        self.commands = commands
        self.calls = []

    def get_command(self, project_id, run_id):
        return self.commands[run_id]

    def resume_run_ids(self, project_id, run_id):
        self.reads = getattr(self, "reads", 0) + 1
        return tuple(sorted(c for c in self.commands if c.startswith(f"{run_id}-r-")))

    def begin_intent(self, intent):
        self.calls.append(("begin", intent.run_id))
        created = intent.run_id not in self.commands
        self.commands.setdefault(intent.run_id, CommandRecord(intent, "intent"))
        return IntentReceipt(created, self.commands[intent.run_id])

    def mark_uncertain(self, project_id, run_id):
        self.calls.append(("uncertain", run_id))

    def reconcile(self, project_id, run_id, result):
        self.calls.append(("reconcile", run_id))
        record = self.commands[run_id]
        self.commands[run_id] = CommandRecord(
            record.intent, "bound", result.binding.deerflow_run_id, result.raw["status"]
        )
        return self.commands[run_id]


class FakeEngine:
    def begin(self):
        return nullcontext(None)


class FakeSubmission:
    def __init__(self, store):
        self.store = store

    def reconcile(self, client, project_id, run_id):
        return self.store.commands[run_id]


def gateway(store, handler):
    client = DeerFlowClient("https://gateway.invalid", transport=httpx.MockTransport(handler))
    gw = DeerFlowRunGateway(client, FakeEngine(), config_sha256="b" * 64, budget=BUDGET)
    gw._store = lambda connection: store
    gw.submission = FakeSubmission(store)
    return gw


def state_handler(next_nodes, requests=None):
    def handler(request):
        if requests is not None:
            requests.append((request.method, request.url.path))
        if request.url.path == "/api/threads/dt1":
            return httpx.Response(
                200,
                json={
                    "thread_id": "dt1",
                    "metadata": {
                        "mis_project_id": PROJECT,
                        "mis_task_id": "brf_1",
                        "mis_thread_id": "thr-brf_1",
                    },
                },
            )
        if request.url.path == "/api/threads/dt1/state":
            return httpx.Response(200, json={"checkpoint_id": "cp1", "next": next_nodes})
        if request.url.path.endswith("/cancel"):
            return httpx.Response(202)
        if request.method == "POST" and request.url.path == "/api/threads/dt1/runs":
            meta = __import__("json").loads(request.content)["metadata"]
            return httpx.Response(
                200,
                json={"run_id": "dr2", "thread_id": "dt1", "status": "pending", "metadata": meta},
            )
        raise AssertionError(request.url.path)

    return handler


@pytest.mark.parametrize(
    ("cmd", "nodes", "pending", "expected"),
    [
        (command(state="intent", upstream=None, runtime=None), [], None, "queued"),
        (command(state="uncertain", upstream=None, runtime=None), [], None, "unknown"),
        (command(runtime="pending"), [], None, "queued"),
        (command(runtime="running"), [], None, "running"),
        (command(state="failed", runtime="error"), [], None, "failed"),
        (command(state="failed", runtime="timeout"), [], None, "failed"),
        (command(state="completed", runtime="success"), [], None, "completed"),
        (command(state="completed", runtime="success"), ["a4"], "que_1", "waiting_user"),
        (command(state="completed", runtime="success"), ["a4"], None, "unknown"),
        (command(runtime="interrupted"), ["a4"], "que_1", "waiting_user"),
        (command(runtime="interrupted"), [], None, "unknown"),
        (command(runtime="brand_new"), [], None, "unknown"),
    ],
)
def test_status_mapping(cmd, nodes, pending, expected):
    gw = gateway(FakeStore({"run_1": cmd}), state_handler(nodes))
    assert gw.status(RECORD, pending_question_id=pending) == expected


def test_cancel_marks_interrupted_run_cancelled():
    store = FakeStore({"run_1": command()})
    requests = []
    gw = gateway(store, state_handler([], requests))
    gw.cancel(RECORD)
    assert ("POST", "/api/threads/dt1/runs/dr1/cancel") in requests
    store.commands["run_1"] = command(runtime="interrupted")
    assert gw.status(RECORD, pending_question_id=None) == "cancelled"


def test_events_without_upstream_binding_are_empty():
    gw = gateway(FakeStore({"run_1": command(state="intent", upstream=None)}), state_handler([]))
    assert list(gw.events(RECORD, max_seconds=1)) == []


def test_lookup_uses_ledger_mapping():
    gw = gateway(FakeStore({"run_1": command()}), state_handler([]))
    assert gw.lookup(PROJECT, "run_1") == RECORD


def answered_question():
    run = RunRef(run_id="run_1", actor="user")
    evidence = Evidence(
        project_id=PROJECT,
        source_type="user_decision",
        locator="que_1",
        excerpt="LAS-A",
        page_or_anchor="answer",
        source_version="1",
        retrieved_by=run,
    )
    question = UserQuestion(
        id="que_1",
        project_id=PROJECT,
        run_id="run_1",
        question="?",
        options=("LAS-A", "LAS-B"),
        context="c",
        answer="LAS-A",
        answered_at=evidence.retrieved_at,
        answer_evidence_id=evidence.id,
        status="answered",
    )
    return question, evidence


def test_resume_records_intent_before_post_and_follows_segment():
    store = FakeStore({"run_1": command(state="completed", runtime="success")})
    requests = []
    gw = gateway(store, state_handler(["a4"], requests))
    question, evidence = answered_question()
    gw.resume(RECORD, question, evidence)
    resume_id = "run_1-r-que_1"
    assert store.calls == [("begin", resume_id), ("uncertain", resume_id), ("reconcile", resume_id)]
    assert ("POST", "/api/threads/dt1/runs") in requests
    assert store.commands[resume_id].upstream_run_id == "dr2"
    assert gw._command_id(RECORD) == resume_id
    store.calls.clear()
    gw.resume(RECORD, question, evidence)
    assert store.calls == []  # existing resume command: never resend


def test_restarted_gateway_follows_the_latest_resume_from_the_ledger():
    commands = {
        "run_1": command(state="completed", runtime="success"),
        "run_1-r-que_1": command("run_1-r-que_1", state="completed", upstream="dr2"),
        "run_1-r-que_2": command("run_1-r-que_2", upstream="dr3", runtime="running"),
        "run_10-r-que_9": command("run_10-r-que_9", upstream="dr9"),
    }
    store = FakeStore(commands)
    gw = gateway(store, state_handler([]))
    assert gw.status(RECORD, pending_question_id=None) == "running"
    assert gw.upstream_run_ids(RECORD) == ("dr1", "dr2", "dr3")
    assert store.reads == 1


def test_resume_rejects_unexpected_checkpoint_shape():
    store = FakeStore({"run_1": command(state="completed", runtime="success")})
    gw = gateway(store, state_handler(["a", "b"]))
    question, evidence = answered_question()
    with pytest.raises(ValueError):
        gw.resume(RECORD, question, evidence)
    assert store.calls == []
