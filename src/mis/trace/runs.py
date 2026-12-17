"""Derive MIS-side C1 spans from BFF run events (Adapter path, P2 spike).

The BFF sees Runtime progress only as normalized events, so this module turns
them into run / task / human / artifact spans on the run's trace. LLM and tool
spans originate inside the DeerFlow Gateway process; their attribute helpers
live in ``tracer.py`` and the Gateway-side hook is verified on a Docker machine.
"""

from __future__ import annotations

import threading

from opentelemetry.trace import Span

from mis.bff.event_log import EventLog, ReplayPage, RunScope
from mis.bff.events import TERMINAL_EVENTS, EventDraft, RunEventEnvelope
from mis.trace.tracer import MisTracer


def _ns(envelope: RunEventEnvelope) -> int:
    return int(envelope.occurred_at.timestamp() * 1e9)


class RunTracer:
    def __init__(self, tracer: MisTracer):
        self.tracer = tracer
        self._roots: dict[tuple[str, str], Span] = {}
        self._tasks: dict[tuple[str, str, str], Span] = {}
        self._humans: dict[tuple[str, str, str], Span] = {}
        self._seen: set[str] = set()
        self._lock = threading.Lock()

    def _child(self, kind, name, env, root, attributes=None, start_time=None):
        return self.tracer.start(
            kind,
            name,
            trace_id=env.trace_id,
            run_id=env.run_id,
            project_id=env.project_id,
            parent=root,
            attributes=attributes,
            start_time=start_time,
        )

    def observe(self, env: RunEventEnvelope) -> None:
        if env.trace_id is None:
            return
        with self._lock:
            if env.event_id in self._seen:
                return
            self._seen.add(env.event_id)
            self._observe(env)

    def _observe(self, env: RunEventEnvelope) -> None:
        run = (env.project_id, env.run_id)
        when = _ns(env)
        root = self._roots.get(run)
        if root is None:
            root = self.tracer.start(
                "run",
                "mis.run",
                trace_id=env.trace_id,
                run_id=env.run_id,
                project_id=env.project_id,
                attributes={"mis.thread_id": env.thread_id},
                start_time=when,
            )
            self._roots[run] = root
        kind = env.event_type
        if kind == "task.updated":
            role = str(env.payload.get("role", "unknown"))
            key = (*run, env.task_id or role)
            state = env.payload.get("state")
            if state in ("started", "running") and key not in self._tasks:
                self._tasks[key] = self._child(
                    "task",
                    f"mis.task {role}",
                    env,
                    root,
                    {"mis.actor": role, "mis.task_id": env.task_id},
                    when,
                )
            elif state in ("completed", "failed", "cancelled"):
                span = self._tasks.pop(key, None) or self._child(
                    "task", f"mis.task {role}", env, root, {"mis.actor": role}, when
                )
                self.tracer.end(span, error=None if state == "completed" else state, end_time=when)
        elif kind == "human.required" and env.refs:
            key = (*run, env.refs[0])
            if key not in self._humans:
                span = self._child(
                    "human", "mis.human.question", env, root, {"mis.question_id": env.refs[0]}, when
                )
                self.tracer.payload(span, "input", dict(env.payload))
                self._humans[key] = span
        elif kind == "artifact.created" and env.refs:
            span = self._child(
                "artifact",
                "mis.artifact.created",
                env,
                root,
                {
                    "mis.artifact_id": env.refs[0],
                    "mis.actor": env.payload.get("role"),
                    "mis.artifact.status": env.payload.get("status"),
                },
                when,
            )
            self.tracer.end(span, end_time=when)
        elif kind == "run.updated":
            root.add_event("mis.status", {"mis.status": str(env.payload.get("status"))}, when)
        elif kind in TERMINAL_EVENTS:
            for key in [k for k in self._tasks if k[:2] == run]:
                self.tracer.end(self._tasks.pop(key), error="run ended", end_time=when)
            for key in [k for k in self._humans if k[:2] == run]:
                self.tracer.end(self._humans.pop(key), error="unanswered", end_time=when)
            status = kind.removeprefix("run.")
            root.set_attribute("mis.status", status)
            self.tracer.end(
                self._roots.pop(run), error=None if status == "completed" else status, end_time=when
            )

    def answered(self, scope: RunScope, question, evidence) -> None:
        with self._lock:
            key = (scope.project_id, scope.run_id, question.id)
            span = self._humans.pop(key, None)
            if span is None:
                root = self._roots.get((scope.project_id, scope.run_id))
                span = self.tracer.start(
                    "human",
                    "mis.human.question",
                    trace_id=scope.trace_id,
                    run_id=scope.run_id,
                    project_id=scope.project_id,
                    parent=root,
                    attributes={"mis.question_id": question.id},
                )
            span.set_attribute("mis.evidence_id", evidence.id)
            self.tracer.payload(
                span, "output", {"answer": question.answer, "answer_evidence_id": evidence.id}
            )
            self.tracer.end(span)


class TracingEventLog:
    """EventLog decorator feeding newly appended events to the RunTracer."""

    def __init__(self, inner: EventLog, run_tracer: RunTracer):
        self.inner = inner
        self.run_tracer = run_tracer

    def append(self, scope: RunScope, draft: EventDraft) -> RunEventEnvelope:
        envelope = self.inner.append(scope, draft)
        self.run_tracer.observe(envelope)
        return envelope

    def read(self, project_id: str, run_id: str, *, after: int = 0, limit: int = 100) -> ReplayPage:
        return self.inner.read(project_id, run_id, after=after, limit=limit)
