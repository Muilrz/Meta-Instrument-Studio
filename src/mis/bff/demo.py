"""Offline demo wiring for developing the BFF and React page without DeerFlow.

Everything here is synthetic and labelled as such. ``DemoGateway`` scripts one
Copilot run: three Specialist task updates, a pause with an A4 question, and,
after the answer, three draft Artifacts and completion. It exercises the same
RunService, event log, SSE and error paths as the real DeerFlow gateway, but it
is not Runtime evidence.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field

from mis.adapters.deerflow import RunBinding, RunEvent, ThreadBinding
from mis.bff.runs import RunRecord
from mis.schemas.artifacts import AgentArtifact, Claim
from mis.schemas.base import now
from mis.schemas.evidence import Evidence
from mis.schemas.project import InstrumentProject
from mis.schemas.provenance import RunRef
from mis.schemas.questions import UserQuestion
from mis.schemas.requirements import RequirementBaseline, RequirementItem
from mis.schemas.tasks import AgentTaskBrief
from mis.schemas.values import Known, Quantity, Unknown

ROLES = ("lab", "research", "procurement")


class InMemoryProjectReader:
    """Implements the ProjectReader subset with ProjectService-like semantics."""

    def __init__(self):
        self._records: dict[tuple[type, str], object] = {}
        self._lock = threading.RLock()

    def add(self, record):
        with self._lock:
            self._records[(type(record), record.id)] = record
            return record

    def get(self, model, identifier):
        with self._lock:
            record = self._records.get((model, identifier))
        if record is None:
            raise KeyError(f"{model.__name__} not found")
        return record

    def list(self, model, project_id=None):
        with self._lock:
            records = [r for (m, _), r in self._records.items() if m is model]
        if project_id is not None:
            records = [
                r
                for r in records
                if (r.id if model is InstrumentProject else r.project_id) == project_id
            ]
        return sorted(records, key=lambda r: r.id)

    def answer_question(self, identifier, *, answer, run):
        with self._lock:
            question = self.get(UserQuestion, identifier)
            if run.actor != "user" or run.run_id != question.run_id:
                raise ValueError("answer requires the question run and a user actor")
            if question.status == "answered" and question.answer == answer:
                return question
            if question.status != "open":
                raise ValueError("question is no longer open")
            if question.options and answer not in question.options:
                raise ValueError("answer must be one of the options")
            evidence = self.add(
                Evidence(
                    project_id=question.project_id,
                    source_type="user_decision",
                    locator=question.id,
                    excerpt=answer,
                    page_or_anchor="answer",
                    source_version="1",
                    retrieved_by=run,
                )
            )
            return self.add(
                UserQuestion.model_validate(
                    {
                        **question.model_dump(),
                        "answer": answer,
                        "status": "answered",
                        "answered_at": now(),
                        "answer_evidence_id": evidence.id,
                    }
                )
            )


@contextmanager
def _scope(reader):
    yield reader


def reader_scope(reader: InMemoryProjectReader):
    return lambda: _scope(reader)


def seed_demo(reader: InMemoryProjectReader) -> InstrumentProject:
    """Synthetic Raman project: one baseline item and one brief per Specialist."""
    project = reader.add(InstrumentProject(name="演示：Raman 光谱仪（合成数据）"))
    item = RequirementItem(
        key="R04",
        name="激光功率",
        metric="laser.max_power",
        comparator="min",
        lower=450,
        unit="mW",
        verification="measure",
    )
    reader.add(
        RequirementBaseline(project_id=project.id, version=1, items=(item,), change_note="初始")
    )
    goals = {
        "lab": "整理实验室已有激光器资料",
        "research": "调研 785 nm 激光器功率要求",
        "procurement": "筛选满足 ≥450 mW 的激光器",
    }
    for role in ROLES:
        reader.add(
            AgentTaskBrief(
                project_id=project.id,
                baseline_version=1,
                requirement_refs=("R04",),
                specialist=role,
                goal=goals[role],
            )
        )
    return project


@dataclass
class _DemoRun:
    record: RunRecord
    brief: AgentTaskBrief
    state: str = "queued"
    segment: int = 0
    lock: threading.Lock = field(default_factory=threading.Lock)


class DemoGateway:
    """Scripted Runtime. ``delay`` spaces events so the page shows progress."""

    def __init__(self, reader: InMemoryProjectReader, *, delay: float = 0.4):
        self.reader = reader
        self.delay = delay
        self.on_artifact: Callable[[AgentArtifact], None] | None = None
        self._runs: dict[tuple[str, str], _DemoRun] = {}

    def start(self, brief, run_id):
        record = RunRecord(brief.project_id, run_id, f"thr-{brief.id}", brief.id)
        self._runs[(brief.project_id, run_id)] = _DemoRun(record, brief)
        return record

    def lookup(self, project_id, run_id):
        run = self._runs.get((project_id, run_id))
        if run is None:
            raise KeyError("run not found")
        return run.record

    def status(self, record, *, pending_question_id):
        return self._runs[(record.project_id, record.run_id)].state

    def cancel(self, record):
        run = self._runs[(record.project_id, record.run_id)]
        with run.lock:
            if run.state not in {"completed", "failed"}:
                run.state = "cancelled"

    def _event(self, run, name, data, n):
        binding = RunBinding(
            ThreadBinding(run.record.project_id, run.record.task_id, run.record.thread_id, "demo"),
            run.record.run_id,
            "demo",
        )
        return RunEvent(binding, "runtime.event", f"{run.segment}-{n}", data, {"event": name})

    def events(self, record, *, max_seconds) -> Iterator[RunEvent]:
        run = self._runs[(record.project_id, record.run_id)]
        with run.lock:
            if run.state in {"completed", "failed", "cancelled", "waiting_user"}:
                return
            run.state = "running"
            segment = run.segment
        script = self._first_segment() if segment == 0 else self._second_segment()
        for n, (name, data) in enumerate(script):
            if run.state == "cancelled":
                return
            time.sleep(self.delay)
            yield self._event(run, name, data, n)
        with run.lock:
            if run.state == "cancelled":
                return
            if segment == 0:
                self.reader.add(
                    UserQuestion(
                        project_id=record.project_id,
                        run_id=record.run_id,
                        brief_id=run.brief.id,
                        question="LAS-A（500 mW）和 LAS-B（450 mW，交期短）选哪个作为首选？",
                        options=("LAS-A", "LAS-B"),
                        context="演示：Procurement 需要用户确认取舍",
                    )
                )
                run.state = "waiting_user"
            else:
                self._artifacts(run)
                run.state = "completed"
        yield self._event(run, "end", None, len(script))

    @staticmethod
    def _first_segment():
        # Same shapes as the pinned DeerFlow task tool: the role is only visible in
        # the fixed description of ``task_started``.
        steps = [
            (
                "custom",
                {
                    "type": "task_started",
                    "task_id": f"call-{r}",
                    "description": f"MIS assigned {r}",
                },
            )
            for r in ROLES
        ]
        steps.append(("messages", [{"type": "ai", "content": "已派发三个 Specialist。"}, {}]))
        steps += [("custom", {"type": "task_completed", "task_id": f"call-{r}"}) for r in ROLES]
        steps.append(("messages", [{"type": "ai", "content": "激光器取舍需要你确认。"}, {}]))
        return steps

    @staticmethod
    def _second_segment():
        return [("messages", [{"type": "ai", "content": "已收到回答，正在汇总三份结果。"}, {}])]

    def _artifacts(self, run):
        project_id = run.record.project_id
        briefs = {b.specialist: b for b in self.reader.list(AgentTaskBrief, project_id)}
        for role in ROLES:
            producer = RunRef(run_id=run.record.run_id, trace_id=run.record.trace_id, actor=role)
            evidence = self.reader.add(
                Evidence(
                    project_id=project_id,
                    source_type="document",
                    locator=f"demo/{role}.md",
                    excerpt="LAS-A 最大输出功率 500 mW（合成资料）",
                    page_or_anchor="power",
                    source_version="demo",
                    retrieved_by=producer,
                )
            )
            value = (
                Unknown(reason="演示：资料未给出")
                if role == "research"
                else Known(value=Quantity(value=500, unit="mW"), evidence_ids=(evidence.id,))
            )
            artifact = self.reader.add(
                AgentArtifact(
                    project_id=project_id,
                    brief_id=briefs.get(role, run.brief).id,
                    artifact_type=role,
                    requirement_refs=("R04",),
                    claims=(
                        Claim(
                            statement=f"{role}：LAS-A 激光功率",
                            subject="LAS-A",
                            metric="laser.max_power",
                            value=value,
                        ),
                    ),
                    produced_by=producer,
                )
            )
            if self.on_artifact is not None:
                self.on_artifact(artifact)

    def resume(self, record, question, evidence):
        run = self._runs[(record.project_id, record.run_id)]
        with run.lock:
            if run.state != "waiting_user":
                raise ValueError("run is not waiting for an answer")
            run.segment += 1
            run.state = "queued"
