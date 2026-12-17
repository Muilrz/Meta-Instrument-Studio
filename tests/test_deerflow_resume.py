"""Offline checks for the state read and A4 resume POST added for the BFF."""

import json

import httpx
import pytest

from mis.adapters.deerflow import DeerFlowClient, DeerFlowError, ThreadBinding

THREAD = ThreadBinding("p1", "task1", "mt1", "dt1")
THREAD_BODY = {
    "thread_id": "dt1",
    "metadata": {"mis_project_id": "p1", "mis_task_id": "task1", "mis_thread_id": "mt1"},
}


def body(run_id="mr1-resume"):
    return {
        "assistant_id": "lead_agent",
        "command": {"resume": {"question_id": "que_1"}},
        "metadata": {
            "mis_project_id": "p1",
            "mis_task_id": "task1",
            "mis_thread_id": "mt1",
            "mis_run_id": run_id,
        },
    }


def client_for(handler):
    return DeerFlowClient("https://gateway.invalid", transport=httpx.MockTransport(handler))


def test_get_state_checks_thread_first_and_shape():
    paths = []

    def handler(request):
        paths.append(request.url.path)
        if request.url.path == "/api/threads/dt1":
            return httpx.Response(200, json=THREAD_BODY)
        return httpx.Response(200, json={"checkpoint_id": "c1", "next": ["node"], "values": {}})

    with client_for(handler) as client:
        assert client.get_state(THREAD)["next"] == ["node"]
    assert paths == ["/api/threads/dt1", "/api/threads/dt1/state"]


@pytest.mark.parametrize("state", [{"next": []}, {"checkpoint_id": "c1", "next": "x"}])
def test_get_state_rejects_bad_shape(state):
    def handler(request):
        if request.url.path == "/api/threads/dt1":
            return httpx.Response(200, json=THREAD_BODY)
        return httpx.Response(200, json=state)

    with client_for(handler) as client, pytest.raises(DeerFlowError, match="invalid_state"):
        client.get_state(THREAD)


def test_resume_run_posts_body_with_key_and_checks_mapping():
    seen = {}

    def handler(request):
        seen["key"] = request.headers["Idempotency-Key"]
        sent = json.loads(request.content)
        seen["body"] = sent
        return httpx.Response(
            200,
            json={
                "run_id": "dr2",
                "thread_id": "dt1",
                "status": "pending",
                "metadata": sent["metadata"],
            },
        )

    with client_for(handler) as client:
        result = client.resume_run(THREAD, "mr1-resume", body(), idempotency_key="k-1")
    assert seen == {"key": "k-1", "body": body()}
    assert result.binding.run_id == "mr1-resume" and result.binding.deerflow_run_id == "dr2"
    assert result.status == "queued"


@pytest.mark.parametrize(
    "bad",
    [
        body("other-run"),
        {**body(), "command": {}},
        {k: v for k, v in body().items() if k != "metadata"},
    ],
)
def test_resume_run_rejects_mismatched_body_before_io(bad):
    def handler(request):
        raise AssertionError("no request expected")

    with client_for(handler) as client, pytest.raises(ValueError):
        client.resume_run(THREAD, "mr1-resume", bad, idempotency_key="k")


def test_resume_run_rejects_response_for_another_run():
    def handler(request):
        meta = {**json.loads(request.content)["metadata"], "mis_run_id": "x"}
        return httpx.Response(
            200, json={"run_id": "dr2", "thread_id": "dt1", "status": "pending", "metadata": meta}
        )

    with client_for(handler) as client, pytest.raises(DeerFlowError, match="run_mapping"):
        client.resume_run(THREAD, "mr1-resume", body(), idempotency_key="k")
