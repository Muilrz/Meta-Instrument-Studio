"""Gateway spool records joined to the MIS run trace (offline, C1 adapter path)."""

import json
import subprocess
import sys

import pytest

from mis.adapters.task_store import CommandRecord
from mis.agents.trace_records import SpoolSink, emit, make_record, spool_name
from mis.bff.event_log import InMemoryEventLog, RunScope
from mis.bff.events import EventDraft, run_started, run_status
from mis.bff.runs import trace_id_for
from mis.trace import MisTracer, redact
from mis.trace.gateway import GatewaySpoolImporter
from mis.trace.redact import MASK
from mis.trace.runs import RunTracer, TracingEventLog
from tests.test_bff_runtime import RECORD, FakeStore, command, gateway, state_handler

SCOPE = RunScope("prj", "thr", "run-1", trace_id_for("run-1"))
LEAD = {"run_id": "dr1"}
LAB = {"run_id": "dr1", "is_subagent": True, "agent_id": "lab"}


def finished_run():
    tracer = MisTracer()
    events = TracingEventLog(InMemoryEventLog(), RunTracer(tracer))
    events.append(SCOPE, run_started("run-1"))
    for state in ("started", "completed"):
        events.append(
            SCOPE,
            EventDraft(
                event_type="task.updated", task_id="c1", payload={"state": state, "role": "lab"}
            ),
        )
    events.append(SCOPE, run_status("run-1", "completed"))
    return tracer


def llm(context, text, **kwargs):
    attributes = {"gen_ai.request.model": "m", "gen_ai.usage.input_tokens": 7}
    return make_record(
        "llm",
        "chat m",
        context,
        start_ns=1,
        attributes=attributes,
        system="SAME PROMPT",
        input={"messages": [text]},
        **kwargs,
    )


def test_records_join_the_run_trace_under_their_role(tmp_path):
    sink = SpoolSink(tmp_path)
    emit(sink, llm(LEAD, "lead", output=["a"]))
    emit(sink, llm(LAB, "token=hunter2", output=["b"]))
    emit(sink, llm(LAB, "x", error=RuntimeError("private detail")))
    emit(sink, llm({"run_id": "other-run"}, "foreign"))
    tracer = finished_run()
    importer = GatewaySpoolImporter(tracer, tmp_path)
    assert importer.collect(SCOPE, ("dr1", "dr1")) == 3
    assert importer.collect(SCOPE, ("dr1",)) == 0  # repeated export adds nothing
    trace = tracer.export(SCOPE.trace_id)
    (root,) = trace["spans"]
    task = next(s for s in root["children"] if s["kind"] == "task")
    lead = next(s for s in root["children"] if s["kind"] == "llm")
    assert lead["attributes"]["mis.actor"] == "copilot"
    assert lead["attributes"]["gen_ai.usage.input_tokens"] == 7
    assert [s["status"] for s in task["children"]] == ["OK", "ERROR"]
    assert all(s["attributes"]["mis.run_id"] == "run-1" for s in task["children"])
    systems = {s["attributes"]["mis.content_ref.system"] for s in (lead, *task["children"])}
    assert len(systems) == 1  # the unchanged prompt is stored once
    dump = json.dumps(trace)
    assert "hunter2" not in dump and "private detail" not in dump and "foreign" not in dump


def test_damaged_or_mislabelled_lines_are_reported_not_imported(tmp_path, caplog):
    foreign = llm({"run_id": "dr2"}, "foreign")
    (tmp_path / spool_name("dr1")).write_text("{broken\n" + json.dumps(foreign) + "\n", "utf-8")
    assert GatewaySpoolImporter(finished_run(), tmp_path).collect(SCOPE, ("dr1",)) == 0
    assert caplog.text.count("invalid Gateway trace record") == 2


@pytest.mark.parametrize("run_id", ["../escape", "a/b", "C:\\x", ""])
def test_spool_names_cannot_leave_the_directory(run_id):
    name = spool_name(run_id)
    assert name.startswith("h-") and "/" not in name and "\\" not in name


def test_usage_counters_stay_readable_but_tokens_are_masked():
    clean = redact(
        {
            "usage_metadata": {"input_tokens": 5, "input_token_details": {"cache_read": 2}},
            "access_token": "abc",
            "refresh_tokens": ["abc"],
            "token": 123,
        }
    )
    assert clean["usage_metadata"] == {
        "input_tokens": 5,
        "input_token_details": {"cache_read": 2},
    }
    assert clean["access_token"] == clean["refresh_tokens"] == clean["token"] == MASK


def test_gateway_names_first_and_resumed_upstream_runs():
    commands = {
        "run_1": command(),
        "run_1-r-q": command("run_1-r-q", upstream="dr2"),
        "run_1-r-z": CommandRecord(command("run_1-r-z").intent, "uncertain"),
    }
    gw = gateway(FakeStore(commands), state_handler([]))
    # Read back from the ledger, so a restarted BFF still names the resumed run.
    assert gw.upstream_run_ids(RECORD) == ("dr1", "dr2")
    for resumed in ("run_1-r-q", "run_1-r-q", "run_1-r-z"):
        gw._follow(RECORD, resumed)
    assert gw.upstream_run_ids(RECORD) == ("dr1", "dr2")


def test_gateway_side_module_does_not_load_opentelemetry():
    code = (
        "import sys, mis.agents.trace_records; "
        "sys.exit(any(m.startswith('opentelemetry') for m in sys.modules))"
    )
    assert subprocess.run([sys.executable, "-c", code], check=False).returncode == 0
