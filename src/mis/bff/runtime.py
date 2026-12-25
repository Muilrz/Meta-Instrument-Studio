"""RunGateway backed by the pinned DeerFlow Adapter and the MIS command ledger.

Not yet exercised against a live Gateway through the BFF (P2 marker: 未接真实
Runtime 验证). Each call reuses Adapter pieces that were verified in the P2
spikes: durable submission, read-only reconciliation, A4 status reconciliation
and the resume POST.

Limitations kept explicit for P2:
- the active resume segment is cached per process and read back from the command
  ledger after a restart; P3 replaces this with persisted MIS runs;
- cancellation is inferred as ``cancelled`` only for cancels issued by this
  process; otherwise an interrupted run without a pending question is ``unknown``.
"""

from __future__ import annotations

import hashlib
import json
import threading
from collections.abc import Callable, Iterator

from sqlalchemy.engine import Engine

from mis.adapters.a4_resume import PauseBinding, reconcile_a4_status, resume_request
from mis.adapters.deerflow import DeerFlowClient, RunEvent, normalize_status
from mis.adapters.task_store import CallBudget, CommandIntent, PostgresTaskRunLinkStore
from mis.adapters.task_submission import DurableTaskSubmission
from mis.bff.runs import RunRecord
from mis.context import ContextPackage
from mis.schemas.evidence import Evidence
from mis.schemas.questions import UserQuestion
from mis.schemas.tasks import AgentTaskBrief


class DeerFlowRunGateway:
    def __init__(
        self,
        client: DeerFlowClient,
        engine: Engine,
        *,
        config_sha256: str,
        budget: CallBudget,
        context_factory: Callable[[AgentTaskBrief, str], ContextPackage] | None = None,
    ):
        self.client = client
        self.engine = engine
        self.config_sha256 = config_sha256
        self.budget = budget
        self.context_factory = context_factory
        self.submission = DurableTaskSubmission(engine)
        self._history: dict[tuple[str, str], list[str]] = {}
        self._cancelled: set[tuple[str, str]] = set()
        self._lock = threading.Lock()

    def _store(self, connection):
        return PostgresTaskRunLinkStore(connection)

    def _resumes(self, record: RunRecord) -> tuple[str, ...]:
        """Resume commands in order; the ledger is read once per run and process."""
        key = (record.project_id, record.run_id)
        with self._lock:
            if key in self._history:
                return tuple(self._history[key])
        with self.engine.begin() as connection:
            stored = self._store(connection).resume_run_ids(*key)
        with self._lock:
            return tuple(self._history.setdefault(key, list(stored)))

    def _command_id(self, record: RunRecord) -> str:
        return (record.run_id, *self._resumes(record))[-1]

    def _command(self, project_id: str, command_id: str):
        with self.engine.begin() as connection:
            return self._store(connection).get_command(project_id, command_id)

    def start(self, brief: AgentTaskBrief, run_id: str) -> RunRecord:
        # Built first: missing facts or an oversized package must fail before any I/O.
        context = self.context_factory(brief, run_id) if self.context_factory else None
        thread = self.client.create_thread(brief.project_id, brief.id, f"thr-{brief.id}")
        self.submission.submit(
            self.client,
            brief,
            thread,
            run_id,
            idempotency_key=f"mis:{run_id}",
            config_sha256=self.config_sha256,
            budget=self.budget,
            context=context,
        )
        return RunRecord(brief.project_id, run_id, thread.thread_id, brief.id)

    def lookup(self, project_id: str, run_id: str) -> RunRecord:
        command = self._command(project_id, run_id)
        thread = command.intent.thread
        return RunRecord(project_id, run_id, thread.thread_id, thread.task_id)

    def status(self, record: RunRecord, *, pending_question_id: str | None) -> str:
        command = self.submission.reconcile(
            self.client, record.project_id, self._command_id(record)
        )
        if command.upstream_run_id is None:
            return "queued" if command.state == "intent" else "unknown"
        runtime = command.runtime_status or "pending"
        if runtime in {"pending", "running"}:
            return normalize_status(runtime)
        if runtime in {"error", "timeout"}:
            return "failed"
        cancelled = (record.project_id, record.run_id) in self._cancelled
        if runtime in {"success", "interrupted"}:
            state = self.client.get_state(command.intent.thread)
            status = reconcile_a4_status("success", state, pending_question_id=pending_question_id)
            if status == "waiting_user":
                return status
            if cancelled:
                return "cancelled"
            return status if runtime == "success" else "unknown"
        return "unknown"

    def cancel(self, record: RunRecord) -> None:
        command = self._command(record.project_id, self._command_id(record))
        self.client.cancel_run(command.link.binding)
        with self._lock:
            self._cancelled.add((record.project_id, record.run_id))

    def events(self, record: RunRecord, *, max_seconds: float) -> Iterator[RunEvent]:
        command = self._command(record.project_id, self._command_id(record))
        if command.upstream_run_id is None:
            return iter(())
        return self.client.stream_events(command.link.binding, max_seconds=max_seconds)

    def resume(self, record: RunRecord, question: UserQuestion, evidence: Evidence) -> None:
        resume_id = f"{record.run_id}-r-{question.id}"
        try:
            # A repeated answer finds the existing resume command: never resend.
            self._command(record.project_id, resume_id)
        except KeyError:
            pass
        else:
            self._follow(record, resume_id)
            return
        parent = self._command(record.project_id, self._command_id(record))
        thread = parent.intent.thread
        state = self.client.get_state(thread)
        nodes = tuple(state["next"])
        pause = PauseBinding(
            parent.link.binding,
            question.id,
            state["checkpoint_id"],
            None,
            nodes[0] if nodes else "",
        )
        key = f"mis:{resume_id}"
        body = resume_request(
            pause,
            question,
            evidence,
            answer=question.answer or "",
            resume_key=key,
            resume_run_id=resume_id,
            current_checkpoint_id=state["checkpoint_id"],
            observed_interrupt_id=None,
            current_pending_nodes=nodes,
        )
        digest = hashlib.sha256(
            json.dumps(body, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        intent = CommandIntent(
            thread,
            resume_id,
            key,
            parent.intent.brief_sha256,
            parent.intent.baseline_version,
            parent.intent.specialist,
            parent.intent.config_sha256,
            digest,
            self.budget,
        )
        with self.engine.begin() as connection:
            receipt = self._store(connection).begin_intent(intent)
        if receipt.created:
            # Same ordering as DurableTaskSubmission: uncertainty is committed first.
            with self.engine.begin() as connection:
                self._store(connection).mark_uncertain(record.project_id, resume_id)
            result = self.client.resume_run(thread, resume_id, body, idempotency_key=key)
            with self.engine.begin() as connection:
                self._store(connection).reconcile(record.project_id, resume_id, result)
        self._follow(record, resume_id)

    def upstream_run_ids(self, record: RunRecord) -> tuple[str, ...]:
        """Upstream runs of this MIS run: the first command plus known resumes."""
        commands = (record.run_id, *self._resumes(record))
        found = (self._command(record.project_id, c).upstream_run_id for c in commands)
        return tuple(upstream for upstream in found if upstream is not None)

    def _follow(self, record: RunRecord, command_id: str) -> None:
        self._resumes(record)
        with self._lock:
            history = self._history[(record.project_id, record.run_id)]
            if command_id not in history:
                history.append(command_id)
            self._cancelled.discard((record.project_id, record.run_id))
