"""FastAPI application: MIS REST / SSE product contract (P2 minimal verification).

Routes are MIS semantics under ``/api/v1``; none mirror DeerFlow routes. Login
is out of scope until P5, but every record lookup is scoped to the project in
the path, and Runtime credentials never leave the server.

SSE: ``id`` is the per-run sequence. Clients reconnect with ``Last-Event-ID``
(or ``?after=``). If the log cannot serve that cursor the stream sends one
``snapshot.required`` event and closes; the client must re-read the run
snapshot. The stream closes after the terminal event or ``stream_seconds``.
"""

from __future__ import annotations

import json
import time
from collections.abc import Iterator
from dataclasses import dataclass

from fastapi import FastAPI, Header, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from mis.adapters.deerflow import DeerFlowError
from mis.bff.errors import ApiError, normalize_error
from mis.bff.events import TERMINAL_EVENTS
from mis.bff.runs import PumpManager, RunService, scoped
from mis.schemas.artifacts import AgentArtifact
from mis.schemas.evidence import Evidence
from mis.schemas.project import InstrumentProject
from mis.schemas.requirements import RequirementBaseline
from mis.schemas.tasks import AgentTaskBrief

API = "/api/v1"


@dataclass
class BffSettings:
    mode: str = "demo"
    stream_seconds: float = 300
    poll_seconds: float = 0.25
    heartbeat_seconds: float = 15


class StartRun(BaseModel):
    brief_id: str = Field(min_length=1, max_length=200)


class Answer(BaseModel):
    answer: str = Field(min_length=1, max_length=4000)


def _dump(record) -> dict:
    return record.model_dump(mode="json")


def _sse(event: str, data: dict, event_id: int | None = None) -> str:
    head = f"id: {event_id}\n" if event_id is not None else ""
    body = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return f"{head}event: {event}\ndata: {body}\n\n"


def _cursor(last_event_id: str | None, after: int) -> int:
    if last_event_id is None:
        return after
    if not last_event_id.isdigit():
        raise ApiError("invalid_request", 422, "Last-Event-ID must be a sequence number")
    return int(last_event_id)


def create_app(
    service: RunService,
    pumps: PumpManager,
    settings: BffSettings | None = None,
    *,
    tracer=None,
    trace_collector=None,
) -> FastAPI:
    settings = settings or BffSettings()
    app = FastAPI(title="MIS BFF", version="0.1.0", docs_url=f"{API}/docs", redoc_url=None)
    app.state.service = service
    app.state.pumps = pumps
    app.state.settings = settings
    app.state.tracer = tracer

    def error_response(_: Request, exc: Exception) -> JSONResponse:
        api = normalize_error(exc)
        return JSONResponse(api.body(), status_code=api.http_status)

    for kind in (ApiError, DeerFlowError, LookupError, ValueError, PermissionError):
        app.add_exception_handler(kind, error_response)

    @app.exception_handler(RequestValidationError)
    def invalid_request(_: Request, exc: RequestValidationError) -> JSONResponse:
        # FastAPI's default body echoes the input; return only field locations.
        fields = [".".join(str(part) for part in err.get("loc", ())) for err in exc.errors()]
        body = ApiError("invalid_request", 422, "Request was rejected by validation").body()
        body["error"]["fields"] = fields
        return JSONResponse(body, status_code=422)

    @app.get(f"{API}/health")
    def health() -> dict:
        return {"status": "ok", "mode": settings.mode}

    @app.get(f"{API}/projects")
    def projects() -> list[dict]:
        with service.reader_scope() as reader:
            return [_dump(p) for p in reader.list(InstrumentProject)]

    @app.get(f"{API}/projects/{{project_id}}")
    def project(project_id: str) -> dict:
        with service.reader_scope() as reader:
            record = scoped(reader, InstrumentProject, project_id, project_id)
            return {
                "project": _dump(record),
                "baselines": [_dump(b) for b in reader.list(RequirementBaseline, project_id)],
                "briefs": [_dump(b) for b in reader.list(AgentTaskBrief, project_id)],
            }

    @app.get(f"{API}/projects/{{project_id}}/artifacts")
    def artifacts(project_id: str) -> list[dict]:
        with service.reader_scope() as reader:
            scoped(reader, InstrumentProject, project_id, project_id)
            return [_dump(a) for a in reader.list(AgentArtifact, project_id)]

    @app.get(f"{API}/projects/{{project_id}}/evidence/{{evidence_id}}")
    def evidence(project_id: str, evidence_id: str) -> dict:
        with service.reader_scope() as reader:
            return _dump(scoped(reader, Evidence, evidence_id, project_id))

    @app.post(f"{API}/projects/{{project_id}}/runs", status_code=202)
    def start_run(project_id: str, body: StartRun) -> dict:
        snapshot = service.start(project_id, body.brief_id)
        pumps.ensure(project_id, snapshot["run_id"])
        return snapshot

    @app.get(f"{API}/projects/{{project_id}}/runs/{{run_id}}")
    def run_snapshot(project_id: str, run_id: str) -> dict:
        return service.snapshot(project_id, run_id)

    @app.post(f"{API}/projects/{{project_id}}/runs/{{run_id}}/cancel")
    def cancel_run(project_id: str, run_id: str) -> dict:
        return service.cancel(project_id, run_id)

    @app.get(f"{API}/projects/{{project_id}}/runs/{{run_id}}/questions")
    def run_questions(project_id: str, run_id: str) -> list[dict]:
        return [_dump(q) for q in service.questions(project_id, run_id)]

    @app.post(f"{API}/projects/{{project_id}}/questions/{{question_id}}/answer")
    def answer_question(project_id: str, question_id: str, body: Answer) -> dict:
        snapshot = service.answer(project_id, question_id, body.answer)
        pumps.ensure(project_id, snapshot["run_id"])
        return snapshot

    @app.get(f"{API}/projects/{{project_id}}/runs/{{run_id}}/events")
    def run_events(
        project_id: str,
        run_id: str,
        after: int = Query(0, ge=0),
        limit: int = Query(100, ge=1, le=500),
    ) -> dict:
        service.gateway.lookup(project_id, run_id)
        page = service.events.read(project_id, run_id, after=after, limit=limit)
        return {
            "events": [e.model_dump(mode="json") for e in page.events],
            "last_sequence": page.last_sequence,
            "snapshot_required": page.snapshot_required,
        }

    @app.get(f"{API}/projects/{{project_id}}/runs/{{run_id}}/trace")
    def run_trace(project_id: str, run_id: str) -> dict:
        """C1 spike export: span tree and redacted payloads kept in process memory."""
        record = service.gateway.lookup(project_id, run_id)
        if tracer is None:
            raise ApiError("not_found", 404, "Record not found")
        # Gateway records attach to exported parent spans, so wait for the end.
        if trace_collector is not None and service.is_terminal(project_id, run_id):
            trace_collector(record)
        return {"run_id": run_id, "storage": "memory-spike", **tracer.export(record.trace_id)}

    @app.get(f"{API}/projects/{{project_id}}/runs/{{run_id}}/stream")
    def run_stream(
        project_id: str,
        run_id: str,
        after: int = Query(0, ge=0),
        last_event_id: str | None = Header(None),
    ) -> StreamingResponse:
        cursor = _cursor(last_event_id, after)
        service.gateway.lookup(project_id, run_id)
        pumps.ensure(project_id, run_id)

        def stream() -> Iterator[str]:
            position = cursor
            deadline = time.monotonic() + settings.stream_seconds
            beat = time.monotonic() + settings.heartbeat_seconds
            yield ": connected\n\n"
            while time.monotonic() < deadline:
                page = service.events.read(project_id, run_id, after=position, limit=100)
                if page.snapshot_required:
                    yield _sse("snapshot.required", {"last_sequence": page.last_sequence})
                    return
                for event in page.events:
                    position = event.sequence
                    yield _sse(event.event_type, event.model_dump(mode="json"), event.sequence)
                    if event.event_type in TERMINAL_EVENTS:
                        return
                if page.events:
                    continue
                if time.monotonic() >= beat:
                    beat = time.monotonic() + settings.heartbeat_seconds
                    yield ": keepalive\n\n"
                time.sleep(settings.poll_seconds)

        return StreamingResponse(
            stream(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    return app
