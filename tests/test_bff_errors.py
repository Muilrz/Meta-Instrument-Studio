import pytest

from mis.adapters.deerflow import DeerFlowError
from mis.adapters.task_store import MappingConflict, MappingPending
from mis.bff.errors import ApiError, normalize_error


@pytest.mark.parametrize(
    ("error", "code", "status", "retryable"),
    [
        (DeerFlowError("timeout"), "runtime_timeout", 504, True),
        (DeerFlowError("transport_error"), "runtime_unavailable", 503, True),
        (DeerFlowError("run_mapping_conflict"), "mapping_conflict", 409, False),
        (DeerFlowError("ambiguous_run_mapping"), "mapping_conflict", 409, False),
        (DeerFlowError("reconciliation_incomplete"), "reconciliation_incomplete", 503, True),
        (DeerFlowError("stream_deadline"), "runtime_stream", 502, True),
        (DeerFlowError("invalid_json"), "runtime_protocol", 502, False),
        (DeerFlowError("http_error", status=401), "runtime_auth", 502, False),
        (DeerFlowError("http_error", status=404), "runtime_not_found", 502, False),
        (DeerFlowError("http_error", status=409), "runtime_conflict", 409, False),
        (DeerFlowError("http_error", status=429), "runtime_rate_limited", 503, True),
        (DeerFlowError("http_error", status=502), "runtime_unavailable", 503, True),
        (DeerFlowError("http_error", status=418), "runtime_error", 502, False),
        (DeerFlowError("new_kind"), "runtime_error", 502, False),
        (MappingPending("x"), "run_pending", 409, True),
        (MappingConflict("x"), "mapping_conflict", 409, False),
        (PermissionError("x"), "forbidden", 403, False),
        (KeyError("x"), "not_found", 404, False),
        (ValueError("x"), "invalid_request", 422, False),
        (RuntimeError("x"), "internal_error", 500, False),
    ],
)
def test_error_mapping(error, code, status, retryable):
    api = normalize_error(error)
    assert (api.code, api.http_status, api.retryable) == (code, status, retryable)


def test_upstream_and_exception_detail_never_leak():
    secret = "postgresql://user:pw@host/db private upstream detail"
    for error in (
        DeerFlowError("http_error", status=500, raw={"detail": secret}),
        ValueError(secret),
        KeyError(secret),
        RuntimeError(secret),
    ):
        body = normalize_error(error).body()
        assert secret not in str(body) and "pw@" not in str(body)


def test_api_error_passes_through_and_is_raisable():
    error = ApiError("conflict", 409, "x")
    assert normalize_error(error) is error
    with pytest.raises(ApiError) as caught:
        raise error
    assert caught.value == ApiError("conflict", 409, "x")
    assert error.body() == {"error": {"code": "conflict", "message": "x", "retryable": False}}
