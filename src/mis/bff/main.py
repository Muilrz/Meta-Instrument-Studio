"""Process entry: ``uv run uvicorn mis.bff.main:app``.

``MIS_BFF_MODE=demo`` (default) serves synthetic data through the scripted
DemoGateway, so the React page can be developed without DeerFlow or Docker.
``MIS_BFF_MODE=deerflow`` wires the real Adapter, command ledger and event log;
it needs ``MIS_DATABASE_URL``, ``DEERFLOW_BASE_URL``, ``DEERFLOW_TOKEN``,
``MIS_BFF_CONFIG_SHA256`` and budget limits in ``.env``, plus the approved
``mis_integration`` schema (task_run_mapping.sql and run_events.sql).
"""

from __future__ import annotations

import os
from contextlib import contextmanager
from decimal import Decimal

from dotenv import dotenv_values
from fastapi import FastAPI
from sqlalchemy.orm import Session

from mis.bff.app import BffSettings, create_app
from mis.bff.event_log import EnginePostgresEventLog, InMemoryEventLog
from mis.bff.runs import PumpManager, RunService
from mis.project_service.db import ROOT


def _config() -> dict[str, str]:
    return {**dotenv_values(ROOT / ".env"), **os.environ}


def build_demo(*, delay: float = 0.4, settings: BffSettings | None = None) -> FastAPI:
    from mis.bff.demo import DemoGateway, InMemoryProjectReader, reader_scope, seed_demo

    reader = InMemoryProjectReader()
    seed_demo(reader)
    gateway = DemoGateway(reader, delay=delay)
    service = RunService(gateway, InMemoryEventLog(), reader_scope(reader))
    gateway.on_artifact = service.record_artifact
    return create_app(service, PumpManager(service), settings or BffSettings(mode="demo"))


def build_deerflow(config: dict[str, str]) -> FastAPI:
    from mis.adapters.deerflow import DeerFlowClient
    from mis.adapters.task_store import CallBudget
    from mis.bff.runtime import DeerFlowRunGateway
    from mis.project_service.db import engine_for
    from mis.project_service.repository import ProjectService

    missing = [
        key
        for key in ("DEERFLOW_BASE_URL", "DEERFLOW_TOKEN", "MIS_BFF_CONFIG_SHA256")
        if not config.get(key)
    ]
    if missing:
        raise RuntimeError("missing BFF settings: " + ", ".join(missing))
    engine = engine_for()
    budget = CallBudget(
        int(config.get("MIS_BFF_MAX_CALLS", "7")),
        int(config.get("MIS_BFF_MAX_INPUT_TOKENS", "687344")),
        int(config.get("MIS_BFF_MAX_OUTPUT_TOKENS", "7168")),
        Decimal(config.get("MIS_BFF_RESERVED_USD", "0.0723184")),
    )
    client = DeerFlowClient(config["DEERFLOW_BASE_URL"], token=config["DEERFLOW_TOKEN"])
    gateway = DeerFlowRunGateway(
        client, engine, config_sha256=config["MIS_BFF_CONFIG_SHA256"], budget=budget
    )

    @contextmanager
    def reader_scope():
        with Session(engine) as session, session.begin():
            yield ProjectService(session)

    service = RunService(gateway, EnginePostgresEventLog(engine), reader_scope)
    return create_app(service, PumpManager(service), BffSettings(mode="deerflow"))


def build_app() -> FastAPI:
    config = _config()
    mode = config.get("MIS_BFF_MODE", "demo")
    if mode == "demo":
        return build_demo()
    if mode == "deerflow":
        return build_deerflow(config)
    raise RuntimeError("MIS_BFF_MODE must be demo or deerflow")


app = build_app()
