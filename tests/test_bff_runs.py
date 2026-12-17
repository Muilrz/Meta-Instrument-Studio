"""RunService ordering and authority rules with in-memory doubles."""

import pytest

from mis.adapters.deerflow import DeerFlowError, RunBinding, RunEvent, ThreadBinding
from mis.bff.demo import DemoGateway, InMemoryProjectReader, reader_scope, seed_demo
from mis.bff.event_log import InMemoryEventLog
from mis.bff.runs import RunService, trace_id_for
from mis.schemas.evidence import Evidence
from mis.schemas.questions import UserQuestion
from mis.schemas.tasks import AgentTaskBrief


@pytest.fixture
def setup():
    reader = InMemoryProjectReader()
    project = seed_demo(reader)
    gateway = DemoGateway(reader, delay=0)
    service = RunService(gateway, InMemoryEventLog(), reader_scope(reader))
    gateway.on_artifact = service.record_artifact
    brief = next(b for b in reader.list(AgentTaskBrief, project.id) if b.specialist == "lab")
    return reader, project, gateway, service, brief


def kinds(service, project_id, run_id):
    return [e.event_type for e in service.events.read(project_id, run_id, limit=500).events]


def test_trace_id_is_stable_hex():
    assert trace_id_for("run-1") == trace_id_for("run-1") != trace_id_for("run-2")
    assert len(trace_id_for("run-1")) == 32 and int(trace_id_for("run-1"), 16) >= 0


def test_stale_brief_and_foreign_brief_are_rejected(setup):
    reader, project, _, service, brief = setup
    reader.add(AgentTaskBrief.model_validate({**brief.model_dump(), "status": "stale"}))
    with pytest.raises(ValueError):
        service.start(project.id, brief.id)
    with pytest.raises(KeyError):
        service.start("prj_other", brief.id)


def test_stream_end_reconciles_instead_of_completing(setup):
    _, project, _, service, brief = setup
    run_id = service.start(project.id, brief.id)["run_id"]
    service.pump(project.id, run_id)
    events = kinds(service, project.id, run_id)
    assert "run.completed" not in events
    assert service.snapshot(project.id, run_id)["status"] == "waiting_user"


def test_stream_transport_error_does_not_decide_outcome(setup):
    _, project, gateway, service, brief = setup
    run_id = service.start(project.id, brief.id)["run_id"]
    record = gateway.lookup(project.id, run_id)
    binding = RunBinding(ThreadBinding(project.id, brief.id, record.thread_id, "x"), run_id, "x")

    def broken(record, *, max_seconds):
        yield RunEvent(binding, "runtime.event", "1", None, {"event": "metadata"})
        raise DeerFlowError("transport_error")

    gateway.events = broken
    service.pump(project.id, run_id)
    events = kinds(service, project.id, run_id)
    assert not any(e in events for e in ("run.completed", "run.failed", "run.cancelled"))


def test_answer_commits_evidence_before_resume(setup):
    reader, project, gateway, service, brief = setup
    run_id = service.start(project.id, brief.id)["run_id"]
    service.pump(project.id, run_id)
    [question] = service.questions(project.id, run_id)
    seen = {}
    original = gateway.resume

    def resume(record, answered, evidence):
        stored = reader.get(UserQuestion, answered.id)
        seen["status"] = stored.status
        seen["evidence"] = reader.get(Evidence, evidence.id)
        original(record, answered, evidence)

    gateway.resume = resume
    service.answer(project.id, question.id, "LAS-A")
    assert seen["status"] == "answered"
    assert seen["evidence"].source_type == "user_decision"
    assert seen["evidence"].retrieved_by.run_id == run_id
    assert seen["evidence"].retrieved_by.trace_id == trace_id_for(run_id)
    service.pump(project.id, run_id)
    assert service.snapshot(project.id, run_id)["status"] == "completed"
    assert kinds(service, project.id, run_id).count("artifact.created") == 3


def test_answer_for_another_project_is_hidden(setup):
    _, project, _, service, brief = setup
    run_id = service.start(project.id, brief.id)["run_id"]
    service.pump(project.id, run_id)
    [question] = service.questions(project.id, run_id)
    with pytest.raises(KeyError):
        service.answer("prj_other", question.id, "LAS-A")


def test_repeated_snapshots_do_not_duplicate_events(setup):
    _, project, _, service, brief = setup
    run_id = service.start(project.id, brief.id)["run_id"]
    service.pump(project.id, run_id)
    before = kinds(service, project.id, run_id)
    service.snapshot(project.id, run_id)
    service.snapshot(project.id, run_id)
    assert kinds(service, project.id, run_id) == before
    assert service.is_terminal(project.id, run_id) is False
