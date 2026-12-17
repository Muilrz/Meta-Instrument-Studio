"""Normalize Adapter, ledger and service errors into safe MIS API errors.

Messages are fixed strings chosen here. Upstream detail (``DeerFlowError.raw``),
exception text and connection details never reach the client.
"""

from __future__ import annotations

from mis.adapters.deerflow import DeerFlowError
from mis.adapters.task_store import MappingConflict, MappingPending


class ApiError(Exception):
    # Not a frozen dataclass: context managers assign __traceback__ on exceptions.
    def __init__(self, code: str, http_status: int, message: str, retryable: bool = False):
        super().__init__(code)
        self.code = code
        self.http_status = http_status
        self.message = message
        self.retryable = retryable

    def __eq__(self, other: object) -> bool:
        return isinstance(other, ApiError) and (
            self.code,
            self.http_status,
            self.message,
            self.retryable,
        ) == (other.code, other.http_status, other.message, other.retryable)

    __hash__ = Exception.__hash__

    def body(self) -> dict[str, object]:
        return {"error": {"code": self.code, "message": self.message, "retryable": self.retryable}}


RUNTIME_PROTOCOL = {
    "invalid_json",
    "invalid_response",
    "invalid_run_id",
    "invalid_run_page",
    "invalid_run_cursor",
    "invalid_state",
}
RUNTIME_STREAM = {
    "stream_deadline",
    "event_too_large",
    "truncated_event",
    "invalid_stream_content_type",
}
RUNTIME_MAPPING = {"thread_mapping_conflict", "run_mapping_conflict", "ambiguous_run_mapping"}


def _runtime(error: DeerFlowError) -> ApiError:
    kind, status = error.kind, error.status
    if kind == "timeout":
        return ApiError("runtime_timeout", 504, "Runtime did not respond in time", True)
    if kind == "transport_error":
        return ApiError("runtime_unavailable", 503, "Runtime is unreachable", True)
    if kind in RUNTIME_MAPPING:
        return ApiError("mapping_conflict", 409, "Runtime record does not match the MIS mapping")
    if kind == "reconciliation_incomplete":
        return ApiError(
            "reconciliation_incomplete", 503, "Run state could not be confirmed yet", True
        )
    if kind in RUNTIME_STREAM:
        return ApiError("runtime_stream", 502, "Runtime event stream was interrupted", True)
    if kind in RUNTIME_PROTOCOL:
        return ApiError("runtime_protocol", 502, "Runtime returned an unexpected response")
    if kind == "http_error" and status is not None:
        if status in {401, 403}:
            return ApiError("runtime_auth", 502, "Runtime rejected the service credentials")
        if status == 404:
            return ApiError("runtime_not_found", 502, "Runtime record is missing")
        if status == 409:
            return ApiError("runtime_conflict", 409, "Runtime rejected a conflicting request")
        if status == 429:
            return ApiError("runtime_rate_limited", 503, "Runtime is rate limited", True)
        if status >= 500:
            return ApiError(
                "runtime_unavailable", 503, "Runtime failed to handle the request", True
            )
    return ApiError("runtime_error", 502, "Runtime request failed")


def normalize_error(exc: BaseException) -> ApiError:
    if isinstance(exc, ApiError):
        return exc
    if isinstance(exc, DeerFlowError):
        return _runtime(exc)
    if isinstance(exc, MappingPending):
        return ApiError("run_pending", 409, "Run is not bound to the Runtime yet", True)
    if isinstance(exc, MappingConflict):
        return ApiError("mapping_conflict", 409, "Request conflicts with an existing record")
    if isinstance(exc, PermissionError):
        return ApiError("forbidden", 403, "Not allowed")
    if isinstance(exc, KeyError | LookupError):
        return ApiError("not_found", 404, "Record not found")
    if isinstance(exc, ValueError):
        return ApiError("invalid_request", 422, "Request was rejected by validation")
    return ApiError("internal_error", 500, "Internal error")
