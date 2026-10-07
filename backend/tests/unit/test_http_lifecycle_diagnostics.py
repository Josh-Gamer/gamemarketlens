"""ASGI transport timing never claims TLS delivery or consumes private content."""

from __future__ import annotations

import asyncio
import hashlib
import json
from datetime import datetime
from typing import Any

import pytest
from starlette.types import Message, Receive, Scope, Send

from game_market_intel.api.request_diagnostics import (
    HEADER,
    RequestDiagnostics,
    request_reference,
)

ID = "11111111-1111-4111-8111-111111111111"
PRIVATE = "PRIVATE_COOKIE_BODY_EXCEPTION_HEADER"
START: Message = {
    "type": "http.response.start",
    "status": 200,
    "headers": [(b"set-cookie", PRIVATE.encode())],
}
BODY: Message = {"type": "http.response.body", "body": PRIVATE.encode()}


def scope(headers: list[tuple[bytes, bytes]] | None = None) -> Scope:
    return {
        "type": "http",
        "path": "/api/v1/research-reports/trial",
        "method": "POST",
        "headers": [(HEADER, ID.encode()), *(headers or [])],
        "query_string": PRIVATE.encode(),
    }


async def no_receive() -> Message:
    raise AssertionError("Observation must not poll receive or consume a body.")


async def no_send(message: Message) -> None:
    pass


def rows(lines: list[str]) -> list[dict[str, Any]]:
    assert PRIVATE not in "".join(lines)
    result = [json.loads(line) for line in lines]
    assert all(row["request_id"] == ID for row in result)
    elapsed = [row["elapsed_ms"] for row in result]
    assert elapsed == sorted(elapsed) and all(value >= 0 for value in elapsed)
    for row in result:
        offset = datetime.fromisoformat(row["utc"]).utcoffset()
        assert offset is not None and offset.total_seconds() == 0
    return result


@pytest.mark.parametrize("chunks", [0, 200])
def test_stream_milestones_are_bounded_and_do_not_acknowledge_browser(
    chunks: int,
) -> None:
    lines: list[str] = []
    sent: list[Message] = []

    async def app(s: Scope, r: Receive, w: Send) -> None:
        await w(START)
        for _ in range(chunks):
            await w({**BODY, "more_body": True})
        await w(BODY)

    async def send(message: Message) -> None:
        sent.append(message)

    asyncio.run(RequestDiagnostics(app, lines.append)(scope(), no_receive, send))
    result = rows(lines)
    assert [(row["event"], row.get("message_kind")) for row in result] == [
        ("request_started", None),
        ("http_send_started", "response_start"),
        ("http_send_returned", "response_start"),
        ("http_send_started", "final_body"),
        ("http_send_returned", "final_body"),
        ("request_finished", None),
    ]
    assert len(sent) == chunks + 2
    assert sent[0]["headers"] == [*START["headers"], (HEADER, ID.encode())]
    assert sent[-1] == BODY
    assert result[-1]["outcome"] == "response_sent"  # Legacy ASGI label.
    assert result[-1]["asgi_send_complete"] is True
    assert result[-1]["browser_delivery"] == "unknown"
    assert result[-1]["application_cancelled"] is False
    assert request_reference() == {}


@pytest.mark.parametrize(
    ("stage", "expected_kind"),
    [("start", "response_start"), ("chunk", "body_chunk"), ("body", "final_body")],
)
def test_send_failure_preserves_exception_and_never_emits_return(
    stage: str, expected_kind: str
) -> None:
    lines: list[str] = []
    error = OSError(PRIVATE)

    async def app(s: Scope, r: Receive, w: Send) -> None:
        await w(START)
        await w({**BODY, "more_body": stage == "chunk"})

    async def send(message: Message) -> None:
        if (message["type"] == "http.response.start") == (stage == "start"):
            raise error

    with pytest.raises(OSError) as raised:
        asyncio.run(RequestDiagnostics(app, lines.append)(scope(), no_receive, send))
    assert raised.value is error
    result = rows(lines)
    assert result[-2]["event"] == "http_send_failed"
    assert result[-2]["message_kind"] == expected_kind
    assert result[-2]["failure_kind"] == "os_error"
    assert not any(
        row["event"] == "http_send_returned" and row["message_kind"] == expected_kind
        for row in result
    )
    assert result[-1]["outcome"] == "exception"
    assert result[-1]["asgi_send_complete"] is False
    assert result[-1]["application_cancelled"] is False
    assert request_reference() == {}


def test_actual_cancellation_while_send_is_blocked_is_observed_and_propagated() -> None:
    lines: list[str] = []

    async def run() -> None:
        entered, release = asyncio.Event(), asyncio.Event()

        async def app(s: Scope, r: Receive, w: Send) -> None:
            await w(START)
            await w(BODY)

        async def send(message: Message) -> None:
            if message["type"] == "http.response.body":
                entered.set()
                await release.wait()

        task = asyncio.create_task(
            RequestDiagnostics(app, lines.append)(scope(), no_receive, send)
        )
        await asyncio.wait_for(entered.wait(), timeout=2)
        assert json.loads(lines[-1])["event"] == "http_send_started"
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert request_reference() == {}

    asyncio.run(run())
    result = rows(lines)
    assert result[-2]["failure_kind"] == "cancelled"
    assert result[-2]["message_kind"] == "final_body"
    assert result[-1]["application_cancelled"] is True
    assert result[-1]["asgi_send_complete"] is False
    assert result[-1]["browser_delivery"] == "unknown"


def test_disconnect_before_send_is_timestamped_once_without_cancelling_app() -> None:
    lines: list[str] = []
    reads = 0

    async def receive() -> Message:
        nonlocal reads
        reads += 1
        return {"type": "http.disconnect"}

    async def app(s: Scope, r: Receive, w: Send) -> None:
        await r()
        await r()
        await w(START)
        await w(BODY)

    asyncio.run(RequestDiagnostics(app, lines.append)(scope(), receive, no_send))
    result = rows(lines)
    assert reads == 2
    assert [row["event"] for row in result].count("http_disconnect_observed") == 1
    assert result[1]["event"] == "http_disconnect_observed"
    assert result[-1]["disconnect_observed"] is True
    assert result[-1]["asgi_send_complete"] is True
    assert result[-1]["browser_delivery"] == "unknown"


@pytest.mark.parametrize("finish", ["partial_body", "missing_trailer", "trailers"])
def test_partial_stream_and_promised_trailers_require_completion(finish: str) -> None:
    lines: list[str] = []

    async def app(s: Scope, r: Receive, w: Send) -> None:
        await w({**START, "trailers": finish != "partial_body"})
        await w({**BODY, "more_body": finish == "partial_body"})
        if finish == "trailers":
            await w(
                {"type": "http.response.trailers", "headers": [], "more_trailers": True}
            )
            await w({"type": "http.response.trailers", "headers": []})

    asyncio.run(RequestDiagnostics(app, lines.append)(scope(), no_receive, no_send))
    result = rows(lines)
    assert result[-1]["asgi_send_complete"] is (finish == "trailers")
    assert result[-1]["outcome"] == (
        "response_sent" if finish == "trailers" else "incomplete"
    )
    assert result[-1]["browser_delivery"] == "unknown"


def test_app_exception_after_send_does_not_erase_completed_asgi_send() -> None:
    lines: list[str] = []
    error = RuntimeError(PRIVATE)

    async def app(s: Scope, r: Receive, w: Send) -> None:
        await w(START)
        await w(BODY)
        raise error

    with pytest.raises(RuntimeError) as raised:
        asyncio.run(RequestDiagnostics(app, lines.append)(scope(), no_receive, no_send))
    assert raised.value is error
    last = rows(lines)[-1]
    assert last["outcome"] == "exception" and last["asgi_send_complete"] is True
    assert last["browser_delivery"] == "unknown"


@pytest.mark.parametrize(
    ("values", "state"),
    [
        ([], "absent"),
        ([b""], "invalid"),
        ([b"too long" * 30], "invalid"),
        ([b"one", b"two"], "invalid"),
        ([b"invalid\r\nheader"], "invalid"),
        ([b"with space"], "invalid"),
        ([b"\xff"], "invalid"),
        ([b"a" * 128], "hashed"),
        ([PRIVATE.encode()], "hashed"),
    ],
)
def test_edge_hint_is_hashed_bounded_not_reflected_and_has_no_authority(
    values: list[bytes], state: str
) -> None:
    lines: list[str] = []
    sent: list[Message] = []

    async def app(s: Scope, r: Receive, w: Send) -> None:
        assert request_reference() == {"request_id": ID}
        await w({**START, "status": 401})
        await w(BODY)

    async def send(message: Message) -> None:
        sent.append(message)

    asyncio.run(
        RequestDiagnostics(app, lines.append)(
            scope([(b"RnDr-ID", value) for value in values]), no_receive, send
        )
    )
    result = rows(lines)
    assert result[0]["render_id_state"] == state
    if state == "hashed":
        assert result[0]["render_id_sha256"] == hashlib.sha256(values[0]).hexdigest()
    else:
        assert "render_id_sha256" not in result[0]
    assert sent[0]["status"] == 401
    assert not any(key.lower() == b"rndr-id" for key, _ in sent[0]["headers"])
