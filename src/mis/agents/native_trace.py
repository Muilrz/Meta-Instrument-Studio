"""Official AgentMiddleware that records every LLM and tool call (C1 L1/L2).

Import only in pinned DeerFlow, configured under ``extensions.middlewares``:
``{"class": "mis.agents.native_trace:TraceMiddleware", "kwargs": {"spool_dir": ...}}``.
DeerFlow installs configured middlewares on the Lead and on every Specialist.
Each provider retry made by an outer middleware is its own LLM record. Requests
and results pass through unchanged.
"""

import asyncio
import time

from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import AIMessage
from langgraph.errors import GraphBubbleUp

from mis.agents.trace_records import SpoolSink, emit, make_record


def _dump(value):
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    if isinstance(value, list | tuple):
        return [_dump(item) for item in value]
    return value if isinstance(value, dict | str | int | float | bool | None) else str(value)


def _tool_name(tool):
    if isinstance(tool, dict):
        return tool.get("name") or (tool.get("function") or {}).get("name")
    return getattr(tool, "name", None)


def _messages(response):
    if isinstance(response, AIMessage):
        return [response]
    response = getattr(response, "model_response", response)
    return list(getattr(response, "result", None) or [])


class TraceMiddleware(AgentMiddleware):
    def __init__(self, spool_dir: str):
        super().__init__()
        self.sink = SpoolSink(spool_dir)

    @staticmethod
    def _llm(request, start, response=None, error=None):
        messages = _messages(response)
        last = next((m for m in reversed(messages) if isinstance(m, AIMessage)), None)
        usage = (last.usage_metadata if last else None) or {}
        metadata = (last.response_metadata if last else None) or {}
        model = getattr(request.model, "model_name", None) or getattr(request.model, "model", None)
        return make_record(
            "llm",
            f"chat {model or 'unknown'}",
            request.runtime.context,
            start_ns=start,
            attributes={
                "gen_ai.request.model": model,
                "gen_ai.response.model": metadata.get("model_name") or metadata.get("model"),
                "gen_ai.response.id": metadata.get("id"),
                "gen_ai.usage.input_tokens": usage.get("input_tokens"),
                "gen_ai.usage.output_tokens": usage.get("output_tokens"),
            },
            system=request.system_message.text if request.system_message else None,
            input={
                "messages": _dump(request.messages),
                "tools": [_tool_name(tool) for tool in request.tools],
            },
            output=_dump(messages) if response is not None else None,
            error=error,
        )

    @staticmethod
    def _tool(request, start, response=None, error=None):
        call = request.tool_call
        args = call.get("args") or {}
        failed = getattr(response, "status", None) == "error"
        return make_record(
            "tool",
            f"execute_tool {call['name']}",
            request.runtime.context,
            start_ns=start,
            attributes={
                "gen_ai.tool.name": call["name"],
                "gen_ai.tool.call.id": call.get("id"),
                "mis.tool.failed": True if failed else None,
                "mis.delegated_role": args.get("subagent_type") if call["name"] == "task" else None,
            },
            input=_dump(args),
            output=_dump(response),
            error=error,
        )

    def wrap_model_call(self, request, handler):
        start = time.time_ns()
        try:
            response = handler(request)
        except BaseException as exc:
            emit(self.sink, self._llm(request, start, error=exc))
            raise
        emit(self.sink, self._llm(request, start, response))
        return response

    async def awrap_model_call(self, request, handler):
        start = time.time_ns()
        try:
            response = await handler(request)
        except BaseException as exc:
            # No await here: a cancelled task must still leave its record.
            emit(self.sink, self._llm(request, start, error=exc))
            raise
        await asyncio.to_thread(emit, self.sink, self._llm(request, start, response))
        return response

    def wrap_tool_call(self, request, handler):
        start = time.time_ns()
        try:
            response = handler(request)
        except GraphBubbleUp:
            # A4 pause is control flow, not a tool failure.
            emit(self.sink, self._tool(request, start))
            raise
        except BaseException as exc:
            emit(self.sink, self._tool(request, start, error=exc))
            raise
        emit(self.sink, self._tool(request, start, response))
        return response

    async def awrap_tool_call(self, request, handler):
        start = time.time_ns()
        try:
            response = await handler(request)
        except GraphBubbleUp:
            emit(self.sink, self._tool(request, start))
            raise
        except BaseException as exc:
            emit(self.sink, self._tool(request, start, error=exc))
            raise
        await asyncio.to_thread(emit, self.sink, self._tool(request, start, response))
        return response
