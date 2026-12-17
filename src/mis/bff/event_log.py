"""Append-only MIS run event log with per-run sequences and replay cursors.

The log is a delivery aid for SSE reconnects, not the source of truth: MIS Run
state and business records stay authoritative. When a client's cursor falls
outside the retained range, the reader is told to re-query a snapshot instead
of guessing (agent_architecture.md 7.2).

Idempotency: drafts with a ``source_key`` are appended at most once per run.
Replaying an identical draft returns the stored envelope; a different draft
under the same key (for example a second, different terminal status) raises
``MappingConflict``.

The PostgreSQL store needs ``docs/spike/sql/run_events.sql`` installed in the
target database; like the command ledger it never runs DDL itself.
"""

from __future__ import annotations

import threading
from collections import deque
from dataclasses import dataclass
from typing import Protocol

from sqlalchemy import (
    BigInteger,
    Column,
    DateTime,
    MetaData,
    PrimaryKeyConstraint,
    String,
    Table,
    UniqueConstraint,
    func,
    select,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.engine import Connection, Engine

from mis.adapters.task_store import MappingConflict
from mis.bff.events import TERMINAL_EVENTS, EventDraft, RunEventEnvelope
from mis.ids import new_id

MAX_PAGE = 500


@dataclass(frozen=True)
class RunScope:
    project_id: str
    thread_id: str
    run_id: str
    trace_id: str | None = None


@dataclass(frozen=True)
class ReplayPage:
    events: tuple[RunEventEnvelope, ...]
    last_sequence: int
    snapshot_required: bool = False


class EventLog(Protocol):
    def append(self, scope: RunScope, draft: EventDraft) -> RunEventEnvelope: ...

    def read(
        self, project_id: str, run_id: str, *, after: int = 0, limit: int = 100
    ) -> ReplayPage: ...


def _check_page(after: int, limit: int) -> None:
    if isinstance(after, bool) or not isinstance(after, int) or after < 0:
        raise ValueError("cursor must be a nonnegative integer")
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= MAX_PAGE:
        raise ValueError(f"limit must be 1..{MAX_PAGE}")


def _same(stored: RunEventEnvelope, draft: EventDraft) -> bool:
    return (stored.event_type, stored.task_id, stored.payload, stored.refs) == (
        draft.event_type,
        draft.task_id,
        draft.payload,
        draft.refs,
    )


def _envelope(scope: RunScope, draft: EventDraft, sequence: int) -> RunEventEnvelope:
    return RunEventEnvelope(
        event_id=new_id("evt"),
        sequence=sequence,
        event_type=draft.event_type,
        project_id=scope.project_id,
        thread_id=scope.thread_id,
        run_id=scope.run_id,
        task_id=draft.task_id,
        trace_id=scope.trace_id,
        occurred_at=draft.occurred_at,
        payload=draft.payload,
        refs=draft.refs,
    )


def _check_scope(scope: RunScope, stored: RunEventEnvelope | None) -> None:
    if stored is not None and (stored.thread_id, stored.trace_id) != (
        scope.thread_id,
        scope.trace_id,
    ):
        raise MappingConflict("run event scope changed")


class _RunBuffer:
    def __init__(self, retain: int):
        self.events: deque[RunEventEnvelope] = deque(maxlen=retain)
        self.keys: dict[str, RunEventEnvelope] = {}
        self.last = 0
        self.terminal: RunEventEnvelope | None = None


class InMemoryEventLog:
    """Bounded per-run buffer for tests and the single-process P2 verification BFF.

    Older events fall out of the window; their cursors then require a snapshot.
    Idempotency keys are remembered for the whole run, not only the window.
    """

    def __init__(self, *, retain: int = 1000):
        if retain < 1:
            raise ValueError("retain must be positive")
        self._retain = retain
        self._runs: dict[tuple[str, str], _RunBuffer] = {}
        self._lock = threading.Lock()

    def append(self, scope: RunScope, draft: EventDraft) -> RunEventEnvelope:
        with self._lock:
            run = self._runs.setdefault((scope.project_id, scope.run_id), _RunBuffer(self._retain))
            _check_scope(scope, run.events[-1] if run.events else None)
            if draft.source_key is not None and draft.source_key in run.keys:
                stored = run.keys[draft.source_key]
                if not _same(stored, draft):
                    raise MappingConflict("event source key reused with different content")
                return stored
            if run.terminal is not None and draft.event_type in TERMINAL_EVENTS:
                raise MappingConflict("run already has a terminal event")
            envelope = _envelope(scope, draft, run.last + 1)
            run.last = envelope.sequence
            run.events.append(envelope)
            if draft.source_key is not None:
                run.keys[draft.source_key] = envelope
            if draft.event_type in TERMINAL_EVENTS:
                run.terminal = envelope
            return envelope

    def read(self, project_id: str, run_id: str, *, after: int = 0, limit: int = 100) -> ReplayPage:
        _check_page(after, limit)
        with self._lock:
            run = self._runs.get((project_id, run_id))
            if run is None:
                return ReplayPage((), 0, snapshot_required=after > 0)
            oldest = run.events[0].sequence if run.events else run.last + 1
            if after > run.last or after < oldest - 1:
                return ReplayPage((), run.last, snapshot_required=True)
            events = tuple(e for e in run.events if e.sequence > after)[:limit]
            return ReplayPage(events, run.last)


metadata = MetaData(schema="mis_integration")
run_events = Table(
    "run_events",
    metadata,
    Column("project_id", String, nullable=False),
    Column("run_id", String, nullable=False),
    Column("sequence", BigInteger, nullable=False),
    Column("event_id", String, nullable=False, unique=True),
    Column("event_type", String, nullable=False),
    Column("thread_id", String, nullable=False),
    Column("task_id", String),
    Column("trace_id", String),
    Column("occurred_at", DateTime(timezone=True), nullable=False),
    Column("payload", JSONB, nullable=False),
    Column("refs", JSONB, nullable=False),
    Column("source_key", String),
    PrimaryKeyConstraint("project_id", "run_id", "sequence"),
    UniqueConstraint("project_id", "run_id", "source_key"),
)


def _from_row(row) -> RunEventEnvelope:
    values = dict(row)
    values.pop("source_key")
    return RunEventEnvelope.model_validate(values)


class PostgresEventLog:
    """Participates in the caller's transaction; never commits or runs DDL.

    A transaction-scoped advisory lock per run serializes sequence assignment
    and idempotency checks across processes.
    """

    def __init__(self, connection: Connection):
        if connection.dialect.name != "postgresql":
            raise ValueError("PostgresEventLog requires PostgreSQL")
        self.connection = connection

    def _key(self, project_id: str, run_id: str):
        return (run_events.c.project_id == project_id) & (run_events.c.run_id == run_id)

    def _lock(self, project_id: str, run_id: str) -> None:
        self.connection.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
            {"key": f"mis.run_events\x1f{project_id}\x1f{run_id}"},
        )

    def append(self, scope: RunScope, draft: EventDraft) -> RunEventEnvelope:
        self._lock(scope.project_id, scope.run_id)
        key = self._key(scope.project_id, scope.run_id)
        latest = (
            self.connection.execute(
                select(run_events).where(key).order_by(run_events.c.sequence.desc()).limit(1)
            )
            .mappings()
            .one_or_none()
        )
        _check_scope(scope, _from_row(latest) if latest else None)
        if draft.source_key is not None:
            row = (
                self.connection.execute(
                    select(run_events).where(key & (run_events.c.source_key == draft.source_key))
                )
                .mappings()
                .one_or_none()
            )
            if row is not None:
                stored = _from_row(row)
                if not _same(stored, draft):
                    raise MappingConflict("event source key reused with different content")
                return stored
        if draft.event_type in TERMINAL_EVENTS:
            terminal = self.connection.execute(
                select(func.count())
                .select_from(run_events)
                .where(key & run_events.c.event_type.in_(sorted(TERMINAL_EVENTS)))
            ).scalar_one()
            if terminal:
                raise MappingConflict("run already has a terminal event")
        envelope = _envelope(scope, draft, (latest["sequence"] if latest else 0) + 1)
        self.connection.execute(
            run_events.insert().values(
                **envelope.model_dump(exclude={"schema_version"}),
                source_key=draft.source_key,
            )
        )
        return envelope

    def read(self, project_id: str, run_id: str, *, after: int = 0, limit: int = 100) -> ReplayPage:
        _check_page(after, limit)
        key = self._key(project_id, run_id)
        last = self.connection.execute(
            select(func.coalesce(func.max(run_events.c.sequence), 0)).where(key)
        ).scalar_one()
        if after > last:
            return ReplayPage((), last, snapshot_required=True)
        rows = (
            self.connection.execute(
                select(run_events)
                .where(key & (run_events.c.sequence > after))
                .order_by(run_events.c.sequence)
                .limit(limit)
            )
            .mappings()
            .all()
        )
        return ReplayPage(tuple(_from_row(row) for row in rows), last)


class EnginePostgresEventLog:
    """EventLog over an Engine: one short transaction per append or read."""

    def __init__(self, engine: Engine):
        self.engine = engine

    def append(self, scope: RunScope, draft: EventDraft) -> RunEventEnvelope:
        with self.engine.begin() as connection:
            return PostgresEventLog(connection).append(scope, draft)

    def read(self, project_id: str, run_id: str, *, after: int = 0, limit: int = 100) -> ReplayPage:
        with self.engine.connect() as connection:
            return PostgresEventLog(connection).read(project_id, run_id, after=after, limit=limit)
