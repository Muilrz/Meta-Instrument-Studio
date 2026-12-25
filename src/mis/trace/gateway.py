"""Merge Gateway LLM/tool records into the MIS run trace (C1 adapter path, P2 spike).

The caller names the upstream runs of an MIS run from its command ledger; a
spool file for any other run is never read. Lead calls hang under the run span,
Specialist calls under that role's task span. Import after the run has ended:
only then are the parent spans exported.
"""

from __future__ import annotations

import json
import logging
import threading
from pathlib import Path
from typing import Any

from opentelemetry.trace import NonRecordingSpan, SpanContext, TraceFlags

from mis.agents.profiles import SPECIALISTS
from mis.agents.trace_records import RECORD_VERSION, spool_name
from mis.bff.event_log import RunScope
from mis.trace.tracer import MisTracer, llm_attributes, tool_attributes

log = logging.getLogger(__name__)


def _parent(span: dict[str, Any] | None):
    if span is None:
        return None
    return NonRecordingSpan(
        SpanContext(
            int(span["trace_id"], 16),
            int(span["span_id"], 16),
            is_remote=True,
            trace_flags=TraceFlags(TraceFlags.SAMPLED),
        )
    )


class GatewaySpoolImporter:
    def __init__(self, tracer: MisTracer, directory: str | Path):
        self.tracer = tracer
        self.directory = Path(directory)
        self._seen: set[str] = set()
        self._lock = threading.Lock()

    def _records(self, upstream_run_id: str) -> list[dict[str, Any]]:
        path = self.directory / spool_name(upstream_run_id)
        if not path.is_file():
            return []
        rows = []
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            try:
                row = json.loads(line)
                valid = (
                    row["v"] == RECORD_VERSION
                    and row["kind"] in ("llm", "tool")
                    and row["upstream_run_id"] == upstream_run_id
                    and isinstance(row["record_id"], str)
                    and row["end_ns"] >= row["start_ns"]
                )
            except (ValueError, KeyError, TypeError):
                valid = False
            if valid:
                rows.append(row)
            else:
                log.error("invalid Gateway trace record: %s line %d", path.name, number)
        return rows

    def collect(self, scope: RunScope, upstream_run_ids: tuple[str, ...]) -> int:
        """Import new records of these upstream runs; returns how many were added."""
        added = 0
        with self._lock:
            spans = self.tracer.skeleton.spans(scope.trace_id)
            root = next((s for s in spans if s["kind"] == "run"), None)
            tasks = {s["attributes"].get("mis.actor"): s for s in spans if s["kind"] == "task"}
            for upstream in dict.fromkeys(upstream_run_ids):
                for row in self._records(upstream):
                    if row["record_id"] not in self._seen:
                        self._add(scope, row, root, tasks)
                        self._seen.add(row["record_id"])
                        added += 1
        return added

    def _add(self, scope, row, root, tasks) -> None:
        actor = row["actor"] if row["actor"] in (*SPECIALISTS, "copilot") else "unknown"
        given = row["attributes"]
        if row["kind"] == "llm":
            attributes = llm_attributes(
                provider="openai",
                model=given.get("gen_ai.request.model") or "unknown",
                response_model=given.get("gen_ai.response.model"),
                input_tokens=given.get("gen_ai.usage.input_tokens"),
                output_tokens=given.get("gen_ai.usage.output_tokens"),
            )
        else:
            attributes = tool_attributes(
                name=given.get("gen_ai.tool.name") or "unknown",
                call_id=given.get("gen_ai.tool.call.id"),
            )
            attributes["mis.delegated_role"] = given.get("mis.delegated_role")
        span = self.tracer.start(
            row["kind"],
            row["name"],
            trace_id=scope.trace_id,
            run_id=scope.run_id,
            project_id=scope.project_id,
            parent=_parent(tasks.get(actor) or root),
            attributes={
                **attributes,
                "mis.actor": actor,
                "deerflow.run_id": row["upstream_run_id"],
            },
            start_time=row["start_ns"],
        )
        for part in ("system", "input", "output"):
            if row.get(part) is not None:
                self.tracer.payload(span, part, row[part])
        error = row["error"] or ("tool_error" if given.get("mis.tool.failed") else None)
        self.tracer.end(span, error=error, end_time=row["end_ns"])
