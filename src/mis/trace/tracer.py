"""C1 Trace adapter path (P2 spike): OpenTelemetry spans with MIS skeleton/payload split.

What this proves for the P2 C1 gate:
- key business spans are created with the OpenTelemetry SDK (AlwaysOn, no
  sampling) and GenAI semantic-convention attributes where they apply;
- every span of a run shares the run's deterministic ``trace_id`` and carries
  ``mis.run_id`` / ``mis.project_id``, so Trace, Evidence, Artifact and Plan
  join on IDs without copying business data;
- L1 skeleton and L2 payload are stored apart; payloads are redacted, stored
  once per SHA-256 and referenced from the skeleton via ``content_ref``;
- a run can be exported as a span tree plus its payloads.

What stays for P3 (formal C1): the PostgreSQL ``trace`` schema, retention
(90 days / permanent) with shared-reference protection, OTLP export from the
DeerFlow Gateway process, and the Trace viewer. Stores here are in memory.
"""

from __future__ import annotations

import contextvars
import hashlib
import json
import threading
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from typing import Any

from opentelemetry import trace
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExporter, SpanExportResult
from opentelemetry.sdk.trace.id_generator import RandomIdGenerator
from opentelemetry.sdk.trace.sampling import ALWAYS_ON
from opentelemetry.trace import Span, Status, StatusCode

from mis.trace.redact import redact

SPAN_KINDS = (
    "run",
    "task",
    "agent",
    "llm",
    "tool",
    "retrieval",
    "memory",
    "rule",
    "artifact",
    "human",
)
# ``system`` is separate so an unchanged prompt is stored once across calls.
PAYLOAD_PARTS = ("system", "input", "output")
PAYLOAD_ATTRS = tuple(f"mis.content_ref.{part}" for part in PAYLOAD_PARTS)
_forced_trace_id: contextvars.ContextVar[int | None] = contextvars.ContextVar(
    "mis_forced_trace_id", default=None
)


class RunIdGenerator(RandomIdGenerator):
    """Root spans take the MIS run's trace id; span ids stay random."""

    def generate_trace_id(self) -> int:
        forced = _forced_trace_id.get()
        return forced if forced is not None else super().generate_trace_id()


class PayloadStore:
    """L2 content addressed by SHA-256 of canonical redacted JSON (stored once)."""

    def __init__(self):
        self._items: dict[str, Any] = {}
        self._lock = threading.Lock()

    def put(self, content: Any) -> str:
        clean = redact(content)
        body = json.dumps(clean, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        ref = "sha256:" + hashlib.sha256(body.encode("utf-8")).hexdigest()
        with self._lock:
            self._items.setdefault(ref, clean)
        return ref

    def get(self, ref: str) -> Any:
        with self._lock:
            return self._items[ref]

    def __len__(self) -> int:
        return len(self._items)


class SkeletonExporter(SpanExporter):
    """Keeps finished spans as L1 skeleton records grouped by trace id."""

    def __init__(self):
        self._spans: dict[str, list[dict[str, Any]]] = {}
        self._lock = threading.Lock()

    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        with self._lock:
            for span in spans:
                ctx = span.get_span_context()
                trace_id = format(ctx.trace_id, "032x")
                attrs = dict(span.attributes or {})
                self._spans.setdefault(trace_id, []).append(
                    {
                        "trace_id": trace_id,
                        "span_id": format(ctx.span_id, "016x"),
                        "parent_span_id": format(span.parent.span_id, "016x")
                        if span.parent
                        else None,
                        "name": span.name,
                        "kind": attrs.get("mis.span_kind"),
                        "start_ns": span.start_time,
                        "end_ns": span.end_time,
                        "duration_ms": round((span.end_time - span.start_time) / 1e6, 3),
                        "status": span.status.status_code.name,
                        "attributes": attrs,
                    }
                )
        return SpanExportResult.SUCCESS

    def shutdown(self) -> None:
        return None

    def spans(self, trace_id: str) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._spans.get(trace_id, ()))


class MisTracer:
    def __init__(self):
        self.payloads = PayloadStore()
        self.skeleton = SkeletonExporter()
        self.provider = TracerProvider(sampler=ALWAYS_ON, id_generator=RunIdGenerator())
        self.provider.add_span_processor(SimpleSpanProcessor(self.skeleton))
        self.tracer = self.provider.get_tracer("mis.trace", "0.1.0")

    def start(
        self,
        kind: str,
        name: str,
        *,
        trace_id: str,
        run_id: str,
        project_id: str,
        parent: Span | None = None,
        attributes: dict[str, Any] | None = None,
        start_time: int | None = None,
    ) -> Span:
        if kind not in SPAN_KINDS:
            raise ValueError("unknown MIS span kind")
        attrs = {
            "mis.span_kind": kind,
            "mis.run_id": run_id,
            "mis.project_id": project_id,
            **{k: v for k, v in (attributes or {}).items() if v is not None},
        }
        token = _forced_trace_id.set(int(trace_id, 16))
        try:
            context = trace.set_span_in_context(parent) if parent is not None else None
            span = self.tracer.start_span(
                name, context=context, attributes=attrs, start_time=start_time
            )
        finally:
            _forced_trace_id.reset(token)
        if parent is None and format(span.get_span_context().trace_id, "032x") != trace_id:
            raise RuntimeError("root span did not take the run trace id")
        return span

    def payload(self, span: Span, direction: str, content: Any) -> str:
        if direction not in PAYLOAD_PARTS:
            raise ValueError("payload direction must be system, input or output")
        ref = self.payloads.put(content)
        span.set_attribute(f"mis.content_ref.{direction}", ref)
        return ref

    @staticmethod
    def end(span: Span, *, error: str | None = None, end_time: int | None = None) -> None:
        if error:
            span.set_status(Status(StatusCode.ERROR, redact(error)))
        else:
            span.set_status(Status(StatusCode.OK))
        span.end(end_time=end_time)

    @contextmanager
    def span(self, kind: str, name: str, **kwargs) -> Iterator[Span]:
        span = self.start(kind, name, **kwargs)
        try:
            yield span
        except Exception as exc:
            self.end(span, error=type(exc).__name__)
            raise
        else:
            self.end(span)

    def export(self, trace_id: str) -> dict[str, Any]:
        """Span tree plus referenced payloads for one run (spike export format)."""
        spans = sorted(self.skeleton.spans(trace_id), key=lambda s: s["start_ns"])
        nodes = {s["span_id"]: {**s, "children": []} for s in spans}
        roots = []
        for node in nodes.values():
            parent = nodes.get(node["parent_span_id"]) if node["parent_span_id"] else None
            (parent["children"] if parent else roots).append(node)
        refs = {
            s["attributes"][attr]
            for s in spans
            for attr in PAYLOAD_ATTRS
            if attr in s["attributes"]
        }
        return {
            "trace_id": trace_id,
            "span_count": len(spans),
            "spans": roots,
            "payloads": {ref: self.payloads.get(ref) for ref in sorted(refs)},
        }


def llm_attributes(
    *,
    provider: str,
    model: str,
    input_tokens: int | None = None,
    output_tokens: int | None = None,
    response_model: str | None = None,
    prompt_version: str | None = None,
    prompt_sha256: str | None = None,
) -> dict[str, Any]:
    """GenAI semantic-convention attributes for an LLM call span."""
    return {
        "gen_ai.operation.name": "chat",
        "gen_ai.provider.name": provider,
        "gen_ai.request.model": model,
        "gen_ai.response.model": response_model,
        "gen_ai.usage.input_tokens": input_tokens,
        "gen_ai.usage.output_tokens": output_tokens,
        "mis.prompt.version": prompt_version,
        "mis.prompt.sha256": prompt_sha256,
    }


def tool_attributes(*, name: str, call_id: str | None = None, retries: int = 0) -> dict[str, Any]:
    return {
        "gen_ai.operation.name": "execute_tool",
        "gen_ai.tool.name": name,
        "gen_ai.tool.call.id": call_id,
        "mis.retry_count": retries,
    }


def agent_attributes(*, name: str, role: str) -> dict[str, Any]:
    return {"gen_ai.operation.name": "invoke_agent", "gen_ai.agent.name": name, "mis.actor": role}
