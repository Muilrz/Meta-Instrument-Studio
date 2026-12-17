import threading

import pytest
from sqlalchemy.exc import DBAPIError

from mis.adapters.task_store import MappingConflict
from mis.bff.event_log import InMemoryEventLog, PostgresEventLog, RunScope
from mis.bff.events import EventDraft, artifact_created, run_started, run_status
from mis.project_service.db import ROOT

SCOPE = RunScope("prj", "thr", "run-1", "a" * 32)


def delta(text, key=None):
    return EventDraft(event_type="message.delta", payload={"text": text}, source_key=key)


def ddl() -> str:
    body = (ROOT / "docs/spike/sql/run_events.sql").read_text(encoding="utf-8")
    return body.replace("BEGIN;", "", 1).rsplit("COMMIT;", 1)[0]


@pytest.fixture
def pg_log(db_engine):
    with db_engine.connect() as connection:
        transaction = connection.begin()
        try:
            connection.exec_driver_sql(ddl())
            yield PostgresEventLog(connection)
        finally:
            transaction.rollback()


@pytest.fixture(params=["memory", "postgres"])
def log(request):
    if request.param == "memory":
        return InMemoryEventLog()
    return request.getfixturevalue("pg_log")


def test_sequences_envelopes_and_replay(log):
    first = log.append(SCOPE, run_started("run-1"))
    second = log.append(SCOPE, delta("a"))
    third = log.append(SCOPE, delta("b"))
    assert [e.sequence for e in (first, second, third)] == [1, 2, 3]
    assert first.event_id.startswith("evt_") and len({first.event_id, second.event_id}) == 2
    assert (second.project_id, second.thread_id, second.run_id) == ("prj", "thr", "run-1")
    assert second.trace_id == "a" * 32 and second.payload == {"text": "a"}
    page = log.read("prj", "run-1", after=1)
    assert [e.sequence for e in page.events] == [2, 3] and page.last_sequence == 3
    assert page.events[0] == second and not page.snapshot_required
    assert [e.sequence for e in log.read("prj", "run-1", after=0, limit=2).events] == [1, 2]
    assert log.read("prj", "run-1", after=3).events == ()


def test_runs_and_projects_are_isolated(log):
    log.append(SCOPE, delta("a"))
    other = RunScope("prj-2", "thr", "run-1")
    assert log.append(other, delta("b")).sequence == 1
    assert [e.payload for e in log.read("prj-2", "run-1").events] == [{"text": "b"}]
    assert log.read("prj", "run-2").events == ()


def test_source_key_idempotency_and_conflict(log):
    once = log.append(SCOPE, artifact_created("art_1", "lab"))
    again = log.append(SCOPE, artifact_created("art_1", "lab"))
    assert once == again and log.read("prj", "run-1").last_sequence == 1
    with pytest.raises(MappingConflict):
        log.append(SCOPE, artifact_created("art_1", "research"))
    keyless = [log.append(SCOPE, delta("same")) for _ in range(2)]
    assert [e.sequence for e in keyless] == [2, 3]


def test_only_one_terminal_event(log):
    done = log.append(SCOPE, run_status("run-1", "completed"))
    assert log.append(SCOPE, run_status("run-1", "completed")) == done
    with pytest.raises(MappingConflict):
        log.append(SCOPE, run_status("run-1", "failed"))


def test_scope_change_is_rejected(log):
    log.append(SCOPE, delta("a"))
    with pytest.raises(MappingConflict):
        log.append(RunScope("prj", "other-thread", "run-1", "a" * 32), delta("b"))


def test_cursor_beyond_log_requires_snapshot(log):
    log.append(SCOPE, delta("a"))
    page = log.read("prj", "run-1", after=5)
    assert page.snapshot_required and page.events == () and page.last_sequence == 1
    assert log.read("prj", "unknown", after=2).snapshot_required


@pytest.mark.parametrize(("after", "limit"), [(-1, 10), (0, 0), (0, 501), (True, 10)])
def test_invalid_cursor_or_limit(log, after, limit):
    with pytest.raises(ValueError):
        log.read("prj", "run-1", after=after, limit=limit)


def test_memory_window_expiry_requires_snapshot():
    log = InMemoryEventLog(retain=2)
    for text in "abc":
        log.append(SCOPE, delta(text))
    assert log.read("prj", "run-1", after=1).events[0].sequence == 2
    expired = log.read("prj", "run-1", after=0)
    assert expired.snapshot_required and expired.last_sequence == 3


def test_memory_keys_outlive_window():
    log = InMemoryEventLog(retain=1)
    first = log.append(SCOPE, artifact_created("art_1", "lab"))
    log.append(SCOPE, delta("a"))
    assert log.append(SCOPE, artifact_created("art_1", "lab")) == first


def test_memory_concurrent_appends_get_unique_sequences():
    log = InMemoryEventLog()

    def worker(n):
        for i in range(50):
            log.append(SCOPE, delta(f"{n}-{i}"))

    threads = [threading.Thread(target=worker, args=(n,)) for n in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    events = log.read("prj", "run-1", limit=500).events
    assert [e.sequence for e in events] == list(range(1, 201))


def test_postgres_rows_are_append_only(pg_log):
    pg_log.append(SCOPE, delta("a"))
    with pytest.raises(DBAPIError, match="append-only"):
        with pg_log.connection.begin_nested():
            pg_log.connection.exec_driver_sql(
                "UPDATE mis_integration.run_events SET payload = '{}'::jsonb"
            )


def test_postgres_constraints_back_up_the_store(pg_log):
    pg_log.append(SCOPE, run_status("run-1", "completed"))
    with pytest.raises(DBAPIError):
        with pg_log.connection.begin_nested():
            pg_log.connection.exec_driver_sql(
                "INSERT INTO mis_integration.run_events (project_id, run_id, sequence, event_id,"
                " event_type, thread_id, occurred_at, payload, refs) VALUES ('prj', 'run-1', 9,"
                " 'evt_x', 'run.failed', 'thr', now(), '{}', '[]')"
            )
