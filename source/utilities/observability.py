import asyncio
import json
import logging
import os
import time
from contextlib import asynccontextmanager
from contextvars import ContextVar
from typing import AsyncIterator
from uuid import uuid4


LOGGER = logging.getLogger("secretstore.observability")
_REQUEST_ID = ContextVar("secretstore_request_id", default=None)
_ACTIVE_REQUESTS = 0
_ACTIVE_REQUESTS_LOCK = asyncio.Lock()
_PERF_LOGS_ENABLED = os.getenv(
    "SECRETSTORE_PERF_LOGS_ENABLED",
    "false"
).strip().lower() in {"1", "true", "yes", "on"}

try:
    _SLOW_LOG_THRESHOLD_MS = max(
        0.0,
        float(os.getenv("SECRETSTORE_SLOW_LOG_THRESHOLD_MS", "250"))
    )
except ValueError:
    _SLOW_LOG_THRESHOLD_MS = 250.0


async def _change_active_requests(delta: int) -> int:
    """
    Update the in-flight request counter and return the new value.
    """
    global _ACTIVE_REQUESTS

    async with _ACTIVE_REQUESTS_LOCK:
        _ACTIVE_REQUESTS = max(0, _ACTIVE_REQUESTS + delta)
        return _ACTIVE_REQUESTS


def _emit_event(event_name: str, **fields) -> None:
    """
    Emit a structured observability log line when performance logging is enabled.
    """
    if not _PERF_LOGS_ENABLED:
        return

    log_record = {
        "event": event_name,
        **fields,
    }
    LOGGER.info(json.dumps(log_record, sort_keys=True))


@asynccontextmanager
async def track_request(operation_name: str) -> AsyncIterator[dict]:
    """
    Attach a request id to the current MCP request and track in-flight concurrency.
    """
    request_id = uuid4().hex
    token = _REQUEST_ID.set(request_id)
    active_requests = await _change_active_requests(1)
    request_state = {
        "operation_name": operation_name,
        "request_id": request_id,
        "active_requests": active_requests,
        "started_at": time.perf_counter(),
    }

    try:
        yield request_state
    finally:
        _REQUEST_ID.reset(token)
        await _change_active_requests(-1)


def get_request_id() -> str | None:
    """
    Return the request id bound to the current MCP request, if one exists.
    """
    return _REQUEST_ID.get()


def log_request_completion(request_state: dict, status_code: int) -> None:
    """
    Log total MCP request duration and concurrency context for one tool invocation.
    """
    duration_ms = round(
        (time.perf_counter() - request_state["started_at"]) * 1000,
        2
    )
    _emit_event(
        "mcp_request",
        operation_name=request_state["operation_name"],
        request_id=request_state["request_id"],
        active_requests=request_state["active_requests"],
        duration_ms=duration_ms,
        status_code=status_code,
    )


def log_dependency_call(
    operation_name: str,
    started_at: float,
    outcome: str = "success"
) -> None:
    """
    Log a slow AWS dependency call so pool contention is visible in service logs.
    """
    duration_ms = round((time.perf_counter() - started_at) * 1000, 2)

    if not _PERF_LOGS_ENABLED or duration_ms < _SLOW_LOG_THRESHOLD_MS:
        return

    _emit_event(
        "dependency_call",
        operation_name=operation_name,
        request_id=get_request_id(),
        duration_ms=duration_ms,
        outcome=outcome,
    )