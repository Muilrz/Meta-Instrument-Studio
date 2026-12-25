"""Gateway-side LLM/tool trace records (C1), without LangChain or OpenTelemetry.

One JSON line per finished call, redacted before it touches the disk. Records
name only the upstream run: MIS maps it to its own run and trace through the
command ledger (``mis.trace.gateway``), so the Runtime never needs MIS trace IDs.
The spool is a P2 spike transport; P3 replaces it with the ``trace`` schema.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import threading
import time
import uuid
from pathlib import Path
from typing import Any

from mis.trace.redact import redact

RECORD_VERSION = 1
log = logging.getLogger(__name__)


def spool_name(upstream_run_id: str) -> str:
    """Run-owned file name; unusual IDs are hashed instead of becoming a path."""
    if re.fullmatch(r"[A-Za-z0-9_-]{1,128}", upstream_run_id):
        return upstream_run_id + ".jsonl"
    return "h-" + hashlib.sha256(upstream_run_id.encode()).hexdigest() + ".jsonl"


class SpoolSink:
    def __init__(self, directory: str | Path):
        self.directory = Path(directory)
        self._lock = threading.Lock()

    def write(self, record: dict[str, Any]) -> None:
        line = json.dumps(record, ensure_ascii=False, sort_keys=True, default=str)
        with self._lock:
            self.directory.mkdir(parents=True, exist_ok=True)
            path = self.directory / spool_name(record["upstream_run_id"])
            with path.open("a", encoding="utf-8", newline="\n") as handle:
                handle.write(line + "\n")


def emit(sink, record: dict[str, Any] | None) -> None:
    """A trace failure never fails the run, but it must be visible in the log."""
    if record is None:
        return
    try:
        sink.write(record)
    except Exception as exc:
        log.error("MIS trace record lost: %s (%s)", record["name"], type(exc).__name__)


def make_record(
    kind: str,
    name: str,
    context: Any,
    *,
    start_ns: int,
    attributes: dict[str, Any],
    system: str | None = None,
    input: Any = None,
    output: Any = None,
    error: BaseException | None = None,
) -> dict[str, Any] | None:
    """Build one redacted record from the DeerFlow runtime context."""
    context = context if isinstance(context, dict) else {}
    run_id = context.get("run_id")
    if not isinstance(run_id, str) or not run_id:
        # Unattributable content is not stored; the gap is logged instead.
        log.error("MIS trace record without run_id: %s", name)
        return None
    child = context.get("is_subagent") is True
    return {
        "v": RECORD_VERSION,
        "record_id": uuid.uuid4().hex,
        "kind": kind,
        "name": name,
        "upstream_run_id": run_id,
        "actor": str(context.get("agent_id") or "unknown") if child else "copilot",
        "start_ns": start_ns,
        "end_ns": time.time_ns(),
        # Class only: provider messages can quote prompts or credentials.
        "error": type(error).__name__ if error is not None else None,
        "attributes": {k: v for k, v in attributes.items() if v is not None},
        "system": redact(system) if system else None,
        "input": redact(input),
        "output": redact(output),
    }
