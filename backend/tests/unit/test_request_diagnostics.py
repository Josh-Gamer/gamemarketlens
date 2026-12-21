"""Correlation, concurrency and privacy without real network or credentials."""

from __future__ import annotations

import asyncio
import json
from typing import Any
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.responses import Response
from starlette.types import Message, Receive, Scope, Send

from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.api.request_diagnostics import (
    HEADER,
    RequestDiagnostics,
    diagnostic_stage,
    refusal,
    request_reference,
)
from game_market_intel.api.web_cache import private_server_error

ID = "11111111-1111-4111-8111-111111111111"
OTHER = "22222222-2222-4222-8222-222222222222"
PRIVATE = "PRIVATE_INPUT_COOKIE_QUERY_BODY_EXCEPTION"


def scope(headers: list[tuple[bytes, bytes]]) -> Scope:
    return {
        "type": "http",
        "method": "POST",
        "path": "/api/v1/reports/report-abcdef123456/presentation",
        "query_string": PRIVATE.encode(),
        "headers": headers + [(b"cookie", PRIVATE.encode())],
    }


@pytest.mark.parametrize(
    "status,reason,kind",
    [
        (403, "enrollment_mismatch", "binding_mismatch"),
        (403, "authorization_denied", "authorization_denied"),
        (403, "account_denied", "account_denied"),
        (401, "anonymous", "authentication_required"),
        (401, "invalid_session", "session_invalid"),
        (409, "source_identity_mismatch", "precondition"),
        (409, "research_queue_duplicate", "conflict"),
        (503, "provider_authentication", "provider_authentication"),
        (503, "service_unavailable", "unavailable"),
        (503, "research_attempt_uncertain", "outcome_unknown"),
        (403, "invalid_session", None),
        (403, PRIVATE, None),
    ],
)
def test_bound_error_class(status: int, reason: str, kind: str | None) -> None:
    log: list[str] = []
    app = FastAPI()

    @app.post("/api/v1/quality-study")
    def endpoint() -> Response:
        return refusal(Response(status_code=status), reason)

    release = "b" * 40 if status == 403 else PRIVATE
    with TestClient(RequestDiagnostics(app, log.append, release=release)) as client:
        reply = client.post(
            "/api/v1/quality-study",
            headers={"X-GML-Request-ID": ID, "X-GML-Error-Class": PRIVATE},
        )
    assert reply.headers["X-GML-Request-ID"] == ID
    assert reply.headers.get("X-GML-Error-Class") == kind
    assert PRIVATE not in "".join(log) and PRIVATE not in str(reply.headers)
    events = [json.loads(row) for row in log if "operation_refused" in row]
    if kind is None:
        assert not events
        return
    (event,) = events
    assert event["operation"] == "quality_study" and event["request_id"] == ID
    assert event["status"] == status and event["reason"] == kind
    assert event["release"] == ("b" * 40 if status == 403 else None)
    assert release not in str(reply.headers)
    outcome = "not_started" if reason == "enrollment_mismatch" else "unknown"
    assert event["business_write"] == event["dispatch"] == event["cost"] == outcome


def test_correlates_worker_business_events_and_preserves_response() -> None:
    receipts: list[str] = []
    sent: list[Message] = []
    reads = 0

    async def receive() -> Message:
        nonlocal reads
        reads += 1
        return {"type": "http.request", "body": PRIVATE.encode()}

    async def send(message: Message) -> None:
        sent.append(message)

    async def app(s: Scope, r: Receive, w: Send) -> None:
        assert (await r())["body"] == PRIVATE.encode()

        def worker() -> None:
            diagnostic_stage("visual_preparation")
            BffResearchObservation(receipts.append).trial_preparation_stop(
                "bindings", "identity_conflict"
            )

        await asyncio.to_thread(worker)
        await w({"type": "http.response.start", "status": 503, "headers": []})
        await w({"type": "http.response.body", "body": b"unchanged"})

    asyncio.run(
        RequestDiagnostics(app, receipts.append)(
            scope([(HEADER, ID.encode())]), receive, send
        )
    )
    rows = [json.loads(line) for line in receipts]
    assert [row["event"] for row in rows] == [
        "request_started",
        "request_stage",
        "trial_preparation_stop",
        "http_send_started",
        "http_send_returned",
        "http_send_started",
        "http_send_returned",
        "request_finished",
    ]
    assert all(row["request_id"] == ID for row in rows)
    assert rows[-1]["status"] == 503
    assert rows[-1]["outcome"] == "response_sent"
    assert rows[-1]["phase"] == "visual_preparation"
    assert (HEADER, ID.encode()) in sent[0]["headers"]
    assert sent[1]["body"] == b"unchanged"
    assert reads == 1 and request_reference() == {}
    assert all(PRIVATE not in line and "abcdef123456" not in line for line in receipts)


@pytest.mark.parametrize(
    "headers",
    [
        [],
        [(HEADER, PRIVATE.encode())],
        [(HEADER, b"\xff")],
        [(HEADER, ID.encode()), (HEADER, ID.encode())],
    ],
)
def test_untrusted_reference_is_replaced_without_logging_it(
    headers: list[tuple[bytes, bytes]],
) -> None:
    receipts: list[str] = []

    async def app(s: Scope, r: Receive, w: Send) -> None:
        pass

    async def receive() -> Message:
        raise AssertionError("Diagnostics must not consume the body.")

    async def send(message: Message) -> None:
        raise AssertionError("Diagnostics must not send a synthetic response.")

    asyncio.run(RequestDiagnostics(app, receipts.append)(scope(headers), receive, send))
    first, last = [json.loads(line) for line in receipts]
    assert UUID(first["request_id"]).version == 4
    assert first["request_id"] != ID
    assert last["outcome"] == "incomplete" and last["status"] is None
    assert PRIVATE not in "".join(receipts)


def test_concurrent_requests_keep_context_and_observe_disconnect() -> None:
    receipts: list[str] = []

    async def receive() -> Message:
        return {"type": "http.disconnect"}

    async def send(message: Message) -> None:
        pass

    async def app(s: Scope, r: Receive, w: Send) -> None:
        before = request_reference()
        await asyncio.sleep(0)
        assert request_reference() == before
        assert await asyncio.to_thread(request_reference) == before
        await r()

    async def run() -> None:
        middleware = RequestDiagnostics(app, receipts.append)
        await asyncio.gather(
            middleware(scope([(HEADER, ID.encode())]), receive, send),
            middleware(scope([(HEADER, OTHER.encode())]), receive, send),
        )
        assert request_reference() == {}

    asyncio.run(run())
    rows = [json.loads(line) for line in receipts]
    for request_id in (ID, OTHER):
        own = [row for row in rows if row["request_id"] == request_id]
        assert [row["event"] for row in own] == [
            "request_started",
            "http_disconnect_observed",
            "request_finished",
        ]
        assert own[-1]["disconnect_observed"] is True
        assert own[-1]["outcome"] == "incomplete"


def test_unhandled_error_keeps_safe_500_reference_and_no_exception_text() -> None:
    receipts: list[str] = []
    app = FastAPI()
    app.add_middleware(RequestDiagnostics, sink=receipts.append)
    app.add_exception_handler(Exception, private_server_error)

    @app.get("/api/v1/failure")
    async def fail() -> None:
        raise RuntimeError(PRIVATE)

    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/api/v1/failure", headers={"X-GML-Request-ID": ID})
    assert response.status_code == 500
    assert response.headers["x-gml-request-id"] == ID
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {"detail": "Internal server error."}
    assert json.loads(receipts[-1])["outcome"] == "exception"
    assert PRIVATE not in "".join(receipts)
    assert request_reference() == {}


def test_observation_failure_cannot_change_response_or_public_assets() -> None:
    calls: list[Any] = []

    def broken_sink(line: str) -> None:
        raise RuntimeError(PRIVATE)

    async def app(s: Scope, r: Receive, w: Send) -> None:
        await w({"type": "http.response.start", "status": 200, "headers": []})
        await w({"type": "http.response.body", "body": b"ok"})

    async def receive() -> Message:
        raise AssertionError("No body read.")

    async def send(message: Message) -> None:
        calls.append(message)

    middleware = RequestDiagnostics(app, broken_sink)
    asyncio.run(middleware(scope([]), receive, send))
    assert calls[-1]["body"] == b"ok"
    calls.clear()
    public = {**scope([]), "path": "/assets/app.js"}
    asyncio.run(middleware(public, receive, send))
    assert calls[0]["headers"] == []
