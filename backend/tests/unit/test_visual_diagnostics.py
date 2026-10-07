"""Image failures stay correlated and private without changing provider policy."""

from __future__ import annotations

import asyncio
import json
import threading
from typing import TYPE_CHECKING
from unittest.mock import MagicMock
from uuid import UUID

import httpx
import pytest
from sqlalchemy.exc import SQLAlchemyError
from starlette.types import Message, Receive, Scope, Send

from game_market_intel.api.request_diagnostics import HEADER, RequestDiagnostics
from game_market_intel.publication.saved_visual import SavedVisualDelivery
from game_market_intel.publication.visual_diagnostics import (
    reset_visual_observer,
    set_visual_observer,
    visual_event,
)
from tools.verification.publication_asset_scenario import VisualScenario

if TYPE_CHECKING:
    from test_durable_visual_cache import durable_config
    from test_saved_visual_cache import prepare
    from test_saved_visual_configuration import NOW
else:
    from tests.unit.test_durable_visual_cache import durable_config
    from tests.unit.test_saved_visual_cache import prepare
    from tests.unit.test_saved_visual_configuration import NOW

PRIVATE = "PRIVATE_CREDENTIAL_BODY_EXCEPTION"
FIRST = "11111111-1111-4111-8111-111111111111"
SECOND = "22222222-2222-4222-8222-222222222222"


@pytest.mark.parametrize(
    ("failure", "stage", "kind", "detail"),
    [
        ("404", "cdn", "validation", "http_response"),
        ("timeout", "cdn", "timeout", "failed"),
        ("redirect", "cdn", "validation", "http_response"),
        ("html", "image_validation", "validation", "failed"),
        ("oversize", "cdn", "validation", "length_rejected"),
        ("compressed", "cdn", "validation", "encoding_rejected"),
    ],
)
def test_records_first_failure_before_cleanup_without_retry(
    failure: str, stage: str, kind: str, detail: str
) -> None:
    rows: list[dict[str, object]] = []
    token = set_visual_observer(rows.append)
    scenario = VisualScenario(failure)
    try:
        result = scenario.provider("a" * 64, UUID(int=1)).prepare(
            14593, "a" * 64, threading.Event(), owner_user_id=UUID(int=1)
        )
    finally:
        reset_visual_observer(token)
    assert not result.images and result.cleanup == "confirmed"
    assert scenario.calls == ["token", "validate", "metadata", "cdn", "revoke"]
    failures = [row for row in rows if row["visual_outcome"] == "failed"]
    assert failures[0]["visual_stage"] == stage
    assert failures[0]["failure_kind"] == kind
    assert any(
        row["visual_stage"] == stage and row["visual_outcome"] == detail for row in rows
    )
    first_failure = rows.index(failures[0])
    revoke = next(
        i for i, row in enumerate(rows) if row["visual_stage"] == "twitch_revoke"
    )
    assert first_failure < revoke
    assert "synthetic-" not in json.dumps(rows)


def test_cleanup_failure_cannot_hide_primary_http_failure() -> None:
    rows: list[dict[str, object]] = []
    token = set_visual_observer(rows.append)
    scenario = VisualScenario("404")

    def wire(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/oauth2/revoke":
            scenario.calls.append("revoke")
            return httpx.Response(500, content=PRIVATE.encode())
        return scenario.wire(request)

    provider = scenario.provider("a" * 64, UUID(int=1))
    provider.transport = httpx.MockTransport(wire)
    try:
        result = provider.prepare(
            14593, "a" * 64, threading.Event(), owner_user_id=UUID(int=1)
        )
    finally:
        reset_visual_observer(token)
    assert not result.images and result.cleanup == "unknown"
    responses = [
        (row["visual_stage"], row["http_status"])
        for row in rows
        if row["visual_outcome"] == "http_response"
    ]
    assert responses[-2:] == [("cdn", 404), ("twitch_revoke", 500)]
    failures = [
        row["visual_stage"] for row in rows if row["visual_outcome"] == "failed"
    ]
    assert failures == ["cdn", "acquisition", "twitch_revoke", "preparation"]
    assert PRIVATE not in json.dumps(rows)


@pytest.mark.parametrize("failure", ["claim", "load", "decode"])
def test_cache_and_claim_failures_are_distinct_and_do_not_read_keys(
    failure: str,
) -> None:
    rows: list[dict[str, object]] = []
    token = set_visual_observer(rows.append)
    c = durable_config()
    admission = MagicMock()
    admission.check.return_value = False
    admission.cache.return_value = b"malformed" if failure == "decode" else None
    if failure == "load":
        admission.cache.side_effect = SQLAlchemyError(PRIVATE)
    secrets = MagicMock(side_effect=AssertionError("No credential access"))
    delivery = SavedVisualDelivery(c, admission, secrets, lambda: NOW)
    try:
        if failure == "claim":
            assert not prepare(delivery)[0].images
            assert any(row["visual_outcome"] == "miss" for row in rows)
            assert any(
                row["visual_stage"] == "claim" and row["visual_outcome"] == "denied"
                for row in rows
            )
        else:
            with pytest.raises(SQLAlchemyError if failure == "load" else ValueError):
                prepare(delivery)
            first = next(row for row in rows if row["visual_outcome"] == "failed")
            assert first["visual_stage"] == (
                "cache_load" if failure == "load" else "cache_decode"
            )
            assert first["failure_kind"] == (
                "database" if failure == "load" else "validation"
            )
        secrets.assert_not_called()
        assert PRIVATE not in json.dumps(rows)
    finally:
        delivery.close()
        reset_visual_observer(token)


def test_concurrent_worker_events_use_request_reference_and_reset_context() -> None:
    receipts: list[str] = []

    async def receive() -> Message:
        return {"type": "http.request", "body": PRIVATE.encode()}

    async def send(message: Message) -> None:
        pass

    async def app(scope: Scope, read: Receive, write: Send) -> None:
        await asyncio.sleep(0)
        await asyncio.to_thread(
            visual_event, "cache_load", "failed", error=SQLAlchemyError(PRIVATE)
        )
        await write({"type": "http.response.start", "status": 503, "headers": []})
        await write({"type": "http.response.body", "body": b"unchanged"})

    async def run() -> None:
        middleware = RequestDiagnostics(app, receipts.append)
        await asyncio.gather(
            *(
                middleware(
                    {
                        "type": "http",
                        "method": "GET",
                        "path": "/api/v1/reports/report-abcdef123456/presentation",
                        "headers": [
                            (HEADER, request.encode()),
                            (b"cookie", PRIVATE.encode()),
                        ],
                        "query_string": PRIVATE.encode(),
                    },
                    receive,
                    send,
                )
                for request in (FIRST, SECOND)
            )
        )
        visual_event("cache_load", "miss")

    asyncio.run(run())
    rows = [json.loads(line) for line in receipts]
    for reference in (FIRST, SECOND):
        own = [row for row in rows if row["request_id"] == reference]
        assert [row["event"] for row in own] == [
            "request_started",
            "visual_diagnostic",
            "http_send_started",
            "http_send_returned",
            "http_send_started",
            "http_send_returned",
            "request_finished",
        ]
        assert own[1]["failure_kind"] == "database"
        assert own[-1]["status"] == 503
    assert len(rows) == 14 and PRIVATE not in "".join(receipts)


def test_allowlist_bounds_and_broken_sink_cannot_change_delivery() -> None:
    rows: list[dict[str, object]] = []
    token = set_visual_observer(rows.append)
    try:
        visual_event(PRIVATE, "failed", error=ValueError(PRIVATE))
        visual_event("cdn", PRIVATE)
        visual_event(
            "cdn",
            "failed",
            error=RuntimeError(PRIVATE),
            http_status=999,
            byte_count=-1,
            image_count=4,
            duration_ms=3_600_001,
        )
    finally:
        reset_visual_observer(token)
    assert rows == [
        {"visual_stage": "cdn", "visual_outcome": "failed", "failure_kind": "internal"}
    ]

    def broken(row: dict[str, object]) -> None:
        raise RuntimeError(PRIVATE)

    token = set_visual_observer(broken)
    scenario = VisualScenario()
    try:
        result = scenario.provider("a" * 64, UUID(int=1)).prepare(
            14593, "a" * 64, threading.Event(), owner_user_id=UUID(int=1)
        )
        assert len(result.images) == 3 and result.cleanup == "confirmed"
    finally:
        reset_visual_observer(token)
