"""MIS DeerFlow extensions in a real LangChain agent graph; no DeerFlow, no provider.

Skipped unless LangChain is installed (CI adds the versions DeerFlow locks):
uv run --isolated --with langchain==1.3.14 --with langchain-core==1.4.9 \
    --with langgraph==1.2.9 pytest tests/test_native_middlewares.py
"""

import asyncio
import json
from typing import Annotated

import pytest

pytest.importorskip("langchain")

from langchain.agents import create_agent  # noqa: E402
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel  # noqa: E402
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage  # noqa: E402
from langchain_core.tools import InjectedToolCallId, tool  # noqa: E402

from mis.agents.completion import AssignedTask  # noqa: E402
from mis.agents.native_completion import RequiredSpecialistsMiddleware  # noqa: E402
from mis.agents.native_trace import TraceMiddleware  # noqa: E402
from mis.ids import new_id  # noqa: E402
from mis.schemas.tasks import TaskBudget  # noqa: E402

ROLES = ("lab", "research", "procurement")
LEAD = {"run_id": "dr-1", "thread_id": "dt"}
CHILD = {**LEAD, "is_subagent": True, "agent_id": "lab"}


class FakeModel(GenericFakeChatModel):
    model_name: str = "fake-model"

    def bind_tools(self, tools, **kwargs):
        return self


def ai(content="", calls=(), **kwargs):
    return AIMessage(content=content, tool_calls=list(calls), **kwargs)


@tool
def lookup(q: str) -> str:
    """Look something up."""
    if q == "boom":
        raise RuntimeError("provider said sk-ABCDEFGHIJKLMNOP")
    return "result for " + q


def run(tmp_path, messages, context, *, asynchronous=False, tools=(lookup,), extra=(), state=None):
    agent = create_agent(
        FakeModel(messages=iter(messages)),
        tools=list(tools),
        system_prompt="SYSTEM",
        middleware=[*extra, TraceMiddleware(str(tmp_path))],
        context_schema=dict,
    )
    value = {"messages": [HumanMessage("question, password=hunter2")], **(state or {})}
    if asynchronous:
        return asyncio.run(agent.ainvoke(value, context=context))
    return agent.invoke(value, context=context)


def lines(tmp_path, name="dr-1"):
    return [json.loads(x) for x in (tmp_path / f"{name}.jsonl").read_text("utf-8").splitlines()]


@pytest.mark.parametrize("asynchronous", [False, True])
def test_every_model_and_tool_call_leaves_one_redacted_record(tmp_path, asynchronous):
    usage = {"input_tokens": 11, "output_tokens": 3, "total_tokens": 14}
    script = [
        ai(calls=[{"name": "lookup", "args": {"q": "laser"}, "id": "c1"}], usage_metadata=usage),
        ai("done"),
    ]
    result = run(tmp_path, script, CHILD, asynchronous=asynchronous)
    assert result["messages"][-1].content == "done"
    first, call, last = lines(tmp_path)
    assert [r["kind"] for r in (first, call, last)] == ["llm", "tool", "llm"]
    assert {r["actor"] for r in (first, call, last)} == {"lab"}
    assert first["attributes"]["gen_ai.usage.input_tokens"] == 11
    assert first["attributes"]["gen_ai.request.model"] == "fake-model"
    assert first["system"] == "SYSTEM" and first["input"]["tools"] == ["lookup"]
    assert call["input"] == {"q": "laser"} and call["output"]["content"] == "result for laser"
    assert call["attributes"]["gen_ai.tool.call.id"] == "c1"
    assert "hunter2" not in json.dumps([first, call, last])
    assert all(r["end_ns"] >= r["start_ns"] for r in (first, call, last))


@pytest.mark.parametrize("asynchronous", [False, True])
def test_failures_are_recorded_without_the_message_and_still_raise(tmp_path, asynchronous):
    script = [ai(calls=[{"name": "lookup", "args": {"q": "boom"}, "id": "c1"}])]
    with pytest.raises(RuntimeError):
        run(tmp_path, script, LEAD, asynchronous=asynchronous)
    failed = lines(tmp_path)[-1]
    assert failed["kind"] == "tool" and failed["error"] == "RuntimeError"
    assert failed["actor"] == "copilot"
    assert "ABCDEFGHIJKLMNOP" not in json.dumps(failed)


def test_trace_storage_failure_does_not_change_the_run(tmp_path, caplog):
    blocked = tmp_path / "file"
    blocked.write_text("not a directory", "utf-8")
    result = run(blocked, [ai("ok")], LEAD)
    assert result["messages"][-1].content == "ok"
    assert "MIS trace record lost" in caplog.text


def test_calls_without_a_run_id_are_not_stored(tmp_path, caplog):
    run(tmp_path, [ai("ok")], {"thread_id": "dt"})
    assert list(tmp_path.iterdir()) == []
    assert "without run_id" in caplog.text


@pytest.fixture
def assignments(records):
    brief, evidence = records[2], records[3]
    return [
        AssignedTask(
            brief.model_copy(
                update={
                    "id": new_id("brf"),
                    "specialist": role,
                    "budget": TaskBudget(model_calls=1),
                }
            ),
            (evidence.model_copy(update={"id": new_id("evd")}),),
            f"CTX-{role}",
        ).dump()
        for role in ROLES
    ]


def test_missing_roles_are_dispatched_with_only_their_own_context(tmp_path, assignments):
    prompts = {}

    @tool
    def task(
        description: str,
        prompt: str,
        subagent_type: str,
        call_id: Annotated[str, InjectedToolCallId],
        context_mode: str = "isolated",
    ) -> ToolMessage:
        """Stand-in for the native delegation tool."""
        prompts[subagent_type] = prompt
        return ToolMessage(
            "{}", tool_call_id=call_id, additional_kwargs={"subagent_status": "completed"}
        )

    summary = json.dumps({"roles": list(ROLES), "summaries": {role: "ok" for role in ROLES}})
    result = run(
        tmp_path,
        [ai("finished too early"), ai(summary)],
        LEAD,
        tools=(task,),
        extra=(RequiredSpecialistsMiddleware(),),
        state={"mis_required_assignments": assignments},
    )
    assert result["mis_execution_report"]["status"] == "completed"
    assert set(prompts) == set(ROLES)
    for role, prompt in prompts.items():
        assert f"CTX-{role}" in prompt
        assert not any(f"CTX-{other}" in prompt for other in ROLES if other != role)
    tools = [r for r in lines(tmp_path) if r["kind"] == "tool"]
    assert {r["attributes"]["mis.delegated_role"] for r in tools} == set(ROLES)
