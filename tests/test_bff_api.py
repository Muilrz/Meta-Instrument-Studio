"""BFF REST / SSE contract against the scripted demo gateway (no DeerFlow, no DB)."""

import json
import time

import pytest
from fastapi.testclient import TestClient

from mis.adapters.deerflow import DeerFlowError
from mis.bff.app import BffSettings
from mis.bff.main import build_demo

API = "/api/v1"


@pytest.fixture
def client():
    app = build_demo(delay=0, settings=BffSettings(stream_seconds=1, poll_seconds=0.01))
    with TestClient(app) as test_client:
        yield test_client
    app.state.pumps.join()


def project_and_brief(client, role="procurement"):
    project_id = client.get(f"{API}/projects").json()[0]["id"]
    detail = client.get(f"{API}/projects/{project_id}").json()
    brief = next(b for b in detail["briefs"] if b["specialist"] == role)
    return project_id, brief["id"]


def wait_status(client, project_id, run_id, status, timeout=5):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        snapshot = client.get(f"{API}/projects/{project_id}/runs/{run_id}").json()
        if snapshot["status"] == status:
            return snapshot
        time.sleep(0.02)
    raise AssertionError(f"run did not reach {status}: {snapshot}")


def sse(client, url, headers=None):
    with client.stream("GET", url, headers=headers or {}) as response:
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        text = "".join(response.iter_text())
    events = []
    for block in text.split("\n\n"):
        fields = {}
        for line in block.splitlines():
            if line.startswith(":"):
                continue
            key, _, value = line.partition(": ")
            fields[key] = value
        if "event" in fields:
            events.append(
                {
                    "id": int(fields["id"]) if "id" in fields else None,
                    "event": fields["event"],
                    "data": json.loads(fields["data"]),
                }
            )
    return text, events


def types(events):
    return [e["event_type"] for e in events]


def test_health_projects_and_briefs(client):
    assert client.get(f"{API}/health").json() == {"status": "ok", "mode": "demo"}
    project_id, _ = project_and_brief(client)
    detail = client.get(f"{API}/projects/{project_id}").json()
    assert detail["project"]["id"] == project_id
    assert {b["specialist"] for b in detail["briefs"]} == {"lab", "research", "procurement"}
    assert detail["baselines"][0]["version"] == 1


def test_full_run_with_question_answer_and_artifacts(client):
    project_id, brief_id = project_and_brief(client)
    started = client.post(f"{API}/projects/{project_id}/runs", json={"brief_id": brief_id})
    assert started.status_code == 202
    run = started.json()
    assert run["task_id"] == brief_id and len(run["trace_id"]) == 32
    run_id = run["run_id"]
    assert "deerflow" not in json.dumps(run).lower()

    paused = wait_status(client, project_id, run_id, "waiting_user")
    [question] = client.get(f"{API}/projects/{project_id}/runs/{run_id}/questions").json()
    assert paused["open_question_ids"] == [question["id"]]
    replay = client.get(f"{API}/projects/{project_id}/runs/{run_id}/events").json()
    kinds = types(replay["events"])
    assert kinds[0] == "run.started" and kinds.count("task.updated") == 6
    assert "human.required" in kinds and "run.completed" not in kinds
    assert [e["sequence"] for e in replay["events"]] == list(range(1, len(kinds) + 1))
    roles = {e["payload"]["role"] for e in replay["events"] if e["event_type"] == "task.updated"}
    assert roles == {"lab", "research", "procurement"}

    rejected = client.post(
        f"{API}/projects/{project_id}/questions/{question['id']}/answer", json={"answer": "LAS-C"}
    )
    assert rejected.status_code == 422 and rejected.json()["error"]["code"] == "invalid_request"
    answered = client.post(
        f"{API}/projects/{project_id}/questions/{question['id']}/answer", json={"answer": "LAS-A"}
    )
    assert answered.status_code == 200
    wait_status(client, project_id, run_id, "completed")

    artifacts = client.get(f"{API}/projects/{project_id}/artifacts").json()
    assert {a["produced_by"]["actor"] for a in artifacts} == {"lab", "research", "procurement"}
    assert all(a["status"] == "draft" for a in artifacts)
    final = client.get(f"{API}/projects/{project_id}/runs/{run_id}/events?limit=500").json()
    kinds = types(final["events"])
    assert kinds.count("artifact.created") == 3 and kinds[-1] == "run.completed"
    assert kinds.count("run.completed") == 1
    created = [e for e in final["events"] if e["event_type"] == "artifact.created"]
    assert {e["refs"][0] for e in created} == {a["id"] for a in artifacts}

    claim = next(a for a in artifacts if a["produced_by"]["actor"] == "lab")["claims"][0]
    evidence_id = claim["value"]["evidence_ids"][0]
    evidence = client.get(f"{API}/projects/{project_id}/evidence/{evidence_id}").json()
    assert evidence["id"] == evidence_id and evidence["project_id"] == project_id


def test_sse_replays_reconnects_and_closes_after_terminal(client):
    project_id, brief_id = project_and_brief(client)
    run_id = client.post(f"{API}/projects/{project_id}/runs", json={"brief_id": brief_id}).json()[
        "run_id"
    ]
    wait_status(client, project_id, run_id, "waiting_user")
    url = f"{API}/projects/{project_id}/runs/{run_id}/stream"

    text, events = sse(client, url)
    assert text.startswith(": connected")
    assert [e["id"] for e in events] == list(range(1, len(events) + 1))
    assert all(e["event"] == e["data"]["event_type"] for e in events)
    cursor = events[-1]["id"]

    question = client.get(f"{API}/projects/{project_id}/runs/{run_id}/questions").json()[0]
    client.post(
        f"{API}/projects/{project_id}/questions/{question['id']}/answer", json={"answer": "LAS-B"}
    )
    wait_status(client, project_id, run_id, "completed")
    _, resumed = sse(client, url, {"Last-Event-ID": str(cursor)})
    assert resumed[0]["id"] == cursor + 1 and resumed[-1]["event"] == "run.completed"
    _, by_query = sse(client, f"{url}?after={cursor}")
    assert [e["id"] for e in by_query] == [e["id"] for e in resumed]


def test_stale_cursor_requires_snapshot(client):
    project_id, brief_id = project_and_brief(client)
    run_id = client.post(f"{API}/projects/{project_id}/runs", json={"brief_id": brief_id}).json()[
        "run_id"
    ]
    url = f"{API}/projects/{project_id}/runs/{run_id}/stream"
    _, events = sse(client, url, {"Last-Event-ID": "9999"})
    assert [e["event"] for e in events] == ["snapshot.required"]
    bad = client.get(url, headers={"Last-Event-ID": "abc"})
    assert bad.status_code == 422


def test_cancel_produces_single_terminal_event(client):
    project_id, brief_id = project_and_brief(client, "lab")
    run_id = client.post(f"{API}/projects/{project_id}/runs", json={"brief_id": brief_id}).json()[
        "run_id"
    ]
    wait_status(client, project_id, run_id, "waiting_user")
    cancelled = client.post(f"{API}/projects/{project_id}/runs/{run_id}/cancel").json()
    assert cancelled["status"] == "cancelled"
    client.post(f"{API}/projects/{project_id}/runs/{run_id}/cancel")
    kinds = types(client.get(f"{API}/projects/{project_id}/runs/{run_id}/events").json()["events"])
    assert kinds.count("run.cancelled") == 1 and kinds[-1] == "run.cancelled"


def test_not_found_and_cross_project_scoping(client):
    project_id, _ = project_and_brief(client)
    for url in (
        f"{API}/projects/prj_missing",
        f"{API}/projects/{project_id}/runs/run_missing",
        f"{API}/projects/{project_id}/evidence/evd_missing",
    ):
        response = client.get(url)
        assert response.status_code == 404
        assert response.json() == {
            "error": {"code": "not_found", "message": "Record not found", "retryable": False}
        }
    start = client.post(f"{API}/projects/other/runs", json={"brief_id": "brf_x"})
    assert start.status_code == 404


def test_validation_errors_do_not_echo_input(client):
    project_id, _ = project_and_brief(client)
    secret = "sk-should-not-echo"
    response = client.post(f"{API}/projects/{project_id}/runs", json={"brief": secret})
    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "invalid_request" and secret not in response.text
    assert body["error"]["fields"] == ["body.brief_id"]


def test_runtime_errors_are_normalized(client):
    project_id, brief_id = project_and_brief(client)
    run_id = client.post(f"{API}/projects/{project_id}/runs", json={"brief_id": brief_id}).json()[
        "run_id"
    ]
    gateway = client.app.state.service.gateway

    def broken(record, *, pending_question_id):
        raise DeerFlowError("http_error", status=500, raw={"detail": "upstream secret"})

    gateway.status = broken
    response = client.get(f"{API}/projects/{project_id}/runs/{run_id}")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "runtime_unavailable"
    assert "upstream secret" not in response.text
