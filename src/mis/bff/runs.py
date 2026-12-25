"""Run orchestration for the BFF: start, status, cancel, event pump and A4 answers.

MIS defines what a run is; the Runtime executes it behind ``RunGateway``. The
BFF never treats stream completion as success: every status shown to a client
comes from ``RunGateway.status`` (authoritative reconciliation) and terminal
events are appended only from that status.
"""

from __future__ import annotations

import hashlib
import logging
import threading
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager
from dataclasses import dataclass
from typing import Any, Protocol

from mis.adapters.deerflow import DeerFlowError, RunEvent
from mis.bff.event_log import EventLog, RunScope
from mis.bff.events import (
    RECONCILE,
    ROLES,
    TERMINAL_EVENTS,
    DeltaBatcher,
    RunEventEnvelope,
    artifact_created,
    human_required,
    normalize_runtime_event,
    run_started,
    run_status,
)
from mis.ids import new_id
from mis.schemas.artifacts import AgentArtifact
from mis.schemas.evidence import Evidence
from mis.schemas.provenance import RunRef
from mis.schemas.questions import UserQuestion
from mis.schemas.tasks import AgentTaskBrief

log = logging.getLogger(__name__)
TERMINAL_STATUSES = frozenset({"completed", "failed", "cancelled"})


def trace_id_for(run_id: str) -> str:
    """Stable OpenTelemetry-sized trace id per MIS run (no extra storage in P2)."""
    return hashlib.sha256(f"mis-trace:{run_id}".encode()).hexdigest()[:32]


@dataclass(frozen=True)
class RunRecord:
    project_id: str
    run_id: str
    thread_id: str
    task_id: str

    @property
    def trace_id(self) -> str:
        return trace_id_for(self.run_id)

    @property
    def scope(self) -> RunScope:
        return RunScope(self.project_id, self.thread_id, self.run_id, self.trace_id)


class RunGateway(Protocol):
    """Runtime side of a MIS run. Implementations: DeerFlow and the offline demo."""

    def start(self, brief: AgentTaskBrief, run_id: str) -> RunRecord: ...

    def lookup(self, project_id: str, run_id: str) -> RunRecord: ...

    def status(self, record: RunRecord, *, pending_question_id: str | None) -> str: ...

    def cancel(self, record: RunRecord) -> None: ...

    def events(self, record: RunRecord, *, max_seconds: float) -> Iterator[RunEvent]: ...

    def resume(self, record: RunRecord, question: UserQuestion, evidence: Evidence) -> None: ...


class ProjectReader(Protocol):
    """Subset of ProjectService used by the BFF."""

    def get(self, model: type, identifier: str) -> Any: ...

    def list(self, model: type, project_id: str | None = None) -> list[Any]: ...

    def answer_question(self, identifier: str, *, answer: str, run: RunRef) -> UserQuestion: ...


ReaderScope = Callable[[], AbstractContextManager[ProjectReader]]


def scoped(reader: ProjectReader, model: type, identifier: str, project_id: str) -> Any:
    """Load a record and hide records of other projects as not found."""
    record = reader.get(model, identifier)
    owner = record.id if model.__name__ == "InstrumentProject" else record.project_id
    if owner != project_id:
        raise KeyError("record not found")
    return record


class RunService:
    def __init__(
        self,
        gateway: RunGateway,
        events: EventLog,
        reader_scope: ReaderScope,
        *,
        observer: Any = None,
    ):
        self.gateway = gateway
        self.events = events
        self.reader_scope = reader_scope
        # Optional C1 hook with ``answered(scope, question, evidence)``.
        self.observer = observer
        self._last_status: dict[tuple[str, str], str] = {}
        self._streamed: dict[tuple[str, str], set[str]] = {}
        self._lock = threading.Lock()

    def start(self, project_id: str, brief_id: str) -> dict[str, Any]:
        with self.reader_scope() as reader:
            brief = scoped(reader, AgentTaskBrief, brief_id, project_id)
        if brief.status == "stale":
            raise ValueError("stale brief rejected")
        record = self.gateway.start(brief, new_id("run"))
        self.events.append(record.scope, run_started(record.run_id))
        return self.snapshot(project_id, record.run_id)

    def _open_questions(self, reader: ProjectReader, record: RunRecord) -> list[UserQuestion]:
        return [
            q
            for q in reader.list(UserQuestion, record.project_id)
            if q.run_id == record.run_id and q.status == "open"
        ]

    def snapshot(
        self, project_id: str, run_id: str, *, tail: DeltaBatcher | None = None
    ) -> dict[str, Any]:
        """Authoritative status plus the replay cursor; appends changes as events.

        ``tail`` holds text of a broken stream. It is written only if the run has
        ended, because otherwise the next pump reads it again from upstream.
        """
        record = self.gateway.lookup(project_id, run_id)
        with self.reader_scope() as reader:
            questions = self._open_questions(reader, record)
        status = self.gateway.status(
            record, pending_question_id=questions[0].id if questions else None
        )
        for question in questions:
            self.events.append(
                record.scope, human_required(question.id, question.question, question.options)
            )
        if tail is not None and status in TERMINAL_STATUSES:
            for draft in tail.flush():
                self.events.append(record.scope, draft)
        key = (project_id, run_id)
        with self._lock:
            changed = self._last_status.get(key) != status
            self._last_status[key] = status
        if changed or status in TERMINAL_STATUSES:
            self.events.append(record.scope, run_status(run_id, status))
        page = self.events.read(project_id, run_id, after=0, limit=1)
        return {
            "project_id": project_id,
            "run_id": run_id,
            "thread_id": record.thread_id,
            "task_id": record.task_id,
            "trace_id": record.trace_id,
            "status": status,
            "last_sequence": page.last_sequence,
            "open_question_ids": [q.id for q in questions],
        }

    def cancel(self, project_id: str, run_id: str) -> dict[str, Any]:
        record = self.gateway.lookup(project_id, run_id)
        self.gateway.cancel(record)
        return self.snapshot(project_id, run_id)

    def _logged(self, project_id: str, run_id: str) -> Iterator[RunEventEnvelope]:
        after = 0
        while True:
            page = self.events.read(project_id, run_id, after=after, limit=500)
            yield from page.events
            if not page.events or page.events[-1].sequence >= page.last_sequence:
                return
            after = page.events[-1].sequence

    def is_terminal(self, project_id: str, run_id: str) -> bool:
        return any(e.event_type in TERMINAL_EVENTS for e in self._logged(project_id, run_id))

    def _known_roles(self, project_id: str, run_id: str) -> dict[str, str]:
        """Roles already logged: a replay may no longer contain ``task_started``."""
        return {
            e.task_id: str(e.payload["role"])
            for e in self._logged(project_id, run_id)
            if e.event_type == "task.updated"
            and e.task_id is not None
            and e.payload.get("role") in ROLES
        }

    def pump(self, project_id: str, run_id: str, *, max_seconds: float = 600) -> None:
        """Copy normalized upstream events into the log, then reconcile once."""
        record = self.gateway.lookup(project_id, run_id)
        first = True
        roles = self._known_roles(project_id, run_id)
        with self._lock:
            streamed = self._streamed.setdefault((project_id, run_id), set())
        batcher = DeltaBatcher(streamed)
        try:
            for event in self.gateway.events(record, max_seconds=max_seconds):
                draft = normalize_runtime_event(event, roles)
                if draft == RECONCILE:
                    for text in batcher.flush():
                        self.events.append(record.scope, text)
                    break
                if first:
                    # One authoritative read so clients see queued -> running.
                    first = False
                    self.snapshot(project_id, run_id)
                if draft is not None:
                    for ready in batcher.add(event, draft):
                        self.events.append(record.scope, ready)
        except DeerFlowError as exc:
            # Transport problems never decide the run outcome; reconcile instead.
            log.warning("run %s event stream stopped: %s", run_id, exc.kind)
        self.snapshot(project_id, run_id, tail=batcher)

    def record_artifact(self, artifact: AgentArtifact, task_id: str | None = None) -> None:
        """Call after the receiving boundary stored a draft; never from SSE content."""
        record = self.gateway.lookup(artifact.project_id, artifact.produced_by.run_id)
        self.events.append(
            record.scope, artifact_created(artifact.id, artifact.produced_by.actor, task_id)
        )

    def questions(self, project_id: str, run_id: str) -> list[UserQuestion]:
        record = self.gateway.lookup(project_id, run_id)
        with self.reader_scope() as reader:
            return self._open_questions(reader, record)

    def answer(self, project_id: str, question_id: str, answer: str) -> dict[str, Any]:
        """Evidence is committed before the resume command is sent (A4)."""
        with self.reader_scope() as reader:
            question = scoped(reader, UserQuestion, question_id, project_id)
            record = self.gateway.lookup(project_id, question.run_id)
            answered = reader.answer_question(
                question_id,
                answer=answer,
                run=RunRef(run_id=question.run_id, trace_id=record.trace_id, actor="user"),
            )
            evidence = reader.get(Evidence, answered.answer_evidence_id)
        if self.observer is not None:
            self.observer.answered(record.scope, answered, evidence)
        self.gateway.resume(record, answered, evidence)
        return self.snapshot(project_id, question.run_id)


class PumpManager:
    """At most one background pump thread per run in this process."""

    def __init__(self, service: RunService, *, max_seconds: float = 600):
        self.service = service
        self.max_seconds = max_seconds
        self._threads: dict[tuple[str, str], threading.Thread] = {}
        self._lock = threading.Lock()

    def ensure(self, project_id: str, run_id: str) -> bool:
        key = (project_id, run_id)
        with self._lock:
            thread = self._threads.get(key)
            if thread is not None and thread.is_alive():
                return False
            if self.service.is_terminal(project_id, run_id):
                return False
            thread = threading.Thread(target=self._run, args=key, daemon=True)
            self._threads[key] = thread
            thread.start()
            return True

    def _run(self, project_id: str, run_id: str) -> None:
        try:
            self.service.pump(project_id, run_id, max_seconds=self.max_seconds)
        except Exception:  # pragma: no cover - background thread must not die loudly
            log.exception("run %s pump failed", run_id)

    def join(self, timeout: float = 5) -> None:
        with self._lock:
            threads = list(self._threads.values())
        for thread in threads:
            thread.join(timeout)
