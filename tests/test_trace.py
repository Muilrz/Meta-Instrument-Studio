"""C1 spike: spans, trace ids, skeleton/payload split, redaction and export."""

import time

import pytest
from fastapi.testclient import TestClient

from mis.bff.app import BffSettings
from mis.bff.main import build_demo
from mis.trace import MisTracer, agent_attributes, llm_attributes, redact, tool_attributes
from mis.trace.redact import MASK

TRACE = "0123456789abcdef0123456789abcdef"
API = "/api/v1"


def test_redaction_masks_keys_and_secret_looking_text():
    value = {
        "Authorization": "Bearer abc.def.ghi",
        "headers": [{"X-Api-Key": "k"}, {"accept": "json"}],
        "text": "use sk-ABCDEFGHIJKLMNOP and Bearer abcdefghijkl here",
        "dsn": "postgresql+psycopg://mis:hunter2@db.example/neondb",
        "note": "password=hunter2; ok",
        "count": 3,
    }
    clean = redact(value)
    flat = str(clean)
    assert clean["Authorization"] == MASK and clean["headers"][0]["X-Api-Key"] == MASK
    assert clean["headers"][1] == {"accept": "json"} and clean["count"] == 3
    for secret in ("sk-ABCDEFGHIJKLMNOP", "abcdefghijkl", "hunter2", "abc.def.ghi"):
        assert secret not in flat
    assert "db.example/neondb" in clean["dsn"]


def test_spans_share_run_trace_and_hierarchy():
    tracer = MisTracer()
    ids = {"trace_id": TRACE, "run_id": "run-1", "project_id": "prj"}
    root = tracer.start("run", "mis.run", **ids)
    agent = tracer.start(
        "agent", "lab", parent=root, attributes=agent_attributes(name="lab", role="lab"), **ids
    )
    with tracer.span(
        "llm",
        "chat gpt-6-luna",
        parent=agent,
        attributes=llm_attributes(
            provider="openai", model="gpt-6-luna", input_tokens=10, output_tokens=2
        ),
        **ids,
    ) as llm:
        tracer.payload(llm, "input", {"messages": [{"role": "user", "content": "hi"}]})
        tracer.payload(llm, "output", {"text": "OK"})
    with pytest.raises(RuntimeError):
        with tracer.span(
            "tool", "search", parent=agent, attributes=tool_attributes(name="s"), **ids
        ):
            raise RuntimeError("token=abc123 leaked?")
    tracer.end(agent)
    tracer.end(root)

    exported = tracer.export(TRACE)
    assert exported["span_count"] == 4
    [run] = exported["spans"]
    assert run["name"] == "mis.run" and run["parent_span_id"] is None
    [lab] = run["children"]
    kinds = [c["kind"] for c in lab["children"]]
    assert kinds == ["llm", "tool"]
    llm_span, tool_span = lab["children"]
    assert all(s["trace_id"] == TRACE for s in (run, lab, llm_span, tool_span))
    assert llm_span["attributes"]["gen_ai.operation.name"] == "chat"
    assert llm_span["attributes"]["gen_ai.usage.input_tokens"] == 10
    assert llm_span["attributes"]["mis.run_id"] == "run-1"
    assert tool_span["status"] == "ERROR" and "abc123" not in str(tool_span)
    refs = [llm_span["attributes"][f"mis.content_ref.{d}"] for d in ("input", "output")]
    assert set(exported["payloads"]) == set(refs)
    assert exported["payloads"][refs[1]] == {"text": "OK"}
    assert "mis.content_ref.input" not in run["attributes"]  # skeleton has refs only


def test_payloads_are_redacted_and_deduplicated():
    tracer = MisTracer()
    ids = {"trace_id": TRACE, "run_id": "run-1", "project_id": "prj"}
    root = tracer.start("run", "mis.run", **ids)
    first = tracer.payload(root, "input", {"api_key": "secret", "q": "same"})
    second = tracer.payload(root, "output", {"q": "same", "api_key": "other-secret"})
    assert first == second and len(tracer.payloads) == 1
    assert tracer.payloads.get(first) == {"api_key": MASK, "q": "same"}
    with pytest.raises(ValueError):
        tracer.payload(root, "sideways", {})
    with pytest.raises(ValueError):
        tracer.start("thinking", "x", **ids)


def test_bff_run_exports_business_spans_on_the_run_trace():
    app = build_demo(delay=0, settings=BffSettings(stream_seconds=1, poll_seconds=0.01))
    with TestClient(app) as client:
        project_id = client.get(f"{API}/projects").json()[0]["id"]
        brief = client.get(f"{API}/projects/{project_id}").json()["briefs"][0]["id"]
        run = client.post(f"{API}/projects/{project_id}/runs", json={"brief_id": brief}).json()
        run_id = run["run_id"]

        def wait(status):
            for _ in range(250):
                snap = client.get(f"{API}/projects/{project_id}/runs/{run_id}").json()
                if snap["status"] == status:
                    return snap
                time.sleep(0.02)
            raise AssertionError(status)

        wait("waiting_user")
        question = client.get(f"{API}/projects/{project_id}/runs/{run_id}/questions").json()[0]
        client.post(
            f"{API}/projects/{project_id}/questions/{question['id']}/answer",
            json={"answer": "LAS-A"},
        )
        wait("completed")
        exported = client.get(f"{API}/projects/{project_id}/runs/{run_id}/trace").json()
        artifacts = client.get(f"{API}/projects/{project_id}/artifacts").json()
    app.state.pumps.join()

    assert exported["trace_id"] == run["trace_id"] and exported["storage"] == "memory-spike"
    [root] = exported["spans"]
    assert root["kind"] == "run" and root["status"] == "OK"
    assert root["attributes"]["mis.status"] == "completed"
    children = root["children"]
    by_kind = {}
    for child in children:
        by_kind.setdefault(child["kind"], []).append(child)
    assert {c["attributes"]["mis.actor"] for c in by_kind["task"]} == {
        "lab",
        "research",
        "procurement",
    }
    assert {c["attributes"]["mis.artifact_id"] for c in by_kind["artifact"]} == {
        a["id"] for a in artifacts
    }
    [human] = by_kind["human"]
    assert human["attributes"]["mis.question_id"] == question["id"]
    output = exported["payloads"][human["attributes"]["mis.content_ref.output"]]
    assert output["answer"] == "LAS-A" and output["answer_evidence_id"].startswith("evd_")
    question_payload = exported["payloads"][human["attributes"]["mis.content_ref.input"]]
    assert question_payload["options"] == ["LAS-A", "LAS-B"]
    every = [root, *children]
    assert all(s["trace_id"] == run["trace_id"] for s in every)
    assert all(s["attributes"]["mis.run_id"] == run_id for s in every)


def test_cancelled_run_closes_open_spans_with_error():
    app = build_demo(delay=0, settings=BffSettings(stream_seconds=1, poll_seconds=0.01))
    with TestClient(app) as client:
        project_id = client.get(f"{API}/projects").json()[0]["id"]
        brief = client.get(f"{API}/projects/{project_id}").json()["briefs"][0]["id"]
        run_id = client.post(f"{API}/projects/{project_id}/runs", json={"brief_id": brief}).json()[
            "run_id"
        ]
        for _ in range(250):
            snap = client.get(f"{API}/projects/{project_id}/runs/{run_id}").json()
            if snap["status"] == "waiting_user":
                break
            time.sleep(0.02)
        client.post(f"{API}/projects/{project_id}/runs/{run_id}/cancel")
        exported = client.get(f"{API}/projects/{project_id}/runs/{run_id}/trace").json()
    app.state.pumps.join()
    [root] = exported["spans"]
    assert root["status"] == "ERROR" and root["attributes"]["mis.status"] == "cancelled"
    [human] = [c for c in root["children"] if c["kind"] == "human"]
    assert human["status"] == "ERROR"
