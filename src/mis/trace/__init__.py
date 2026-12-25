"""C1 Trace: P2 spike of the OpenTelemetry adapter path (formal infrastructure in P3).

``redact`` is imported eagerly; the tracer loads on first use, so the Gateway
process can reuse the redaction rules without needing OpenTelemetry.
"""

from mis.trace.redact import redact

_TRACER = ("MisTracer", "agent_attributes", "llm_attributes", "tool_attributes")
__all__ = ["MisTracer", "agent_attributes", "llm_attributes", "redact", "tool_attributes"]


def __getattr__(name):
    if name in _TRACER:
        from mis.trace import tracer

        return getattr(tracer, name)
    raise AttributeError(name)
