-- PROPOSAL ONLY for the P2 verification BFF. Not an Alembic migration.
-- Apply only to an approved target using its migration owner. CI tests run the
-- statements between BEGIN and COMMIT inside a rolled-back transaction.
BEGIN;
CREATE SCHEMA IF NOT EXISTS mis_integration;
CREATE TABLE mis_integration.run_events (
    project_id text NOT NULL,
    run_id text NOT NULL,
    sequence bigint NOT NULL CHECK (sequence > 0),
    event_id text NOT NULL UNIQUE,
    event_type text NOT NULL CHECK (event_type IN (
        'run.started', 'run.updated', 'task.updated', 'message.delta',
        'artifact.created', 'human.required',
        'run.completed', 'run.failed', 'run.cancelled'
    )),
    thread_id text NOT NULL,
    task_id text,
    trace_id text CHECK (trace_id ~ '^[0-9a-f]{32}$'),
    occurred_at timestamptz NOT NULL,
    payload jsonb NOT NULL CHECK (jsonb_typeof(payload) = 'object'),
    refs jsonb NOT NULL CHECK (jsonb_typeof(refs) = 'array'),
    source_key text,
    PRIMARY KEY (project_id, run_id, sequence),
    UNIQUE (project_id, run_id, source_key)
);
-- At most one terminal event per run, enforced in the database as well.
CREATE UNIQUE INDEX run_events_one_terminal
    ON mis_integration.run_events (project_id, run_id)
    WHERE event_type IN ('run.completed', 'run.failed', 'run.cancelled');
-- Append-only: events are a delivery log; corrections are new events.
CREATE FUNCTION mis_integration.reject_run_event_change() RETURNS trigger
    LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'run events are append-only';
END $$;
CREATE TRIGGER run_events_append_only BEFORE UPDATE OR DELETE ON mis_integration.run_events
    FOR EACH ROW EXECUTE FUNCTION mis_integration.reject_run_event_change();
-- Grants follow task_run_mapping.sql: only the approved MIS backend role gets
-- USAGE and SELECT/INSERT; no grants to mis_runtime.
COMMIT;
