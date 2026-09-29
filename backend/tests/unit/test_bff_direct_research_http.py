"""Strict request framing and the single receive-owner cancellation boundary."""

from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING

import pytest
from starlette.requests import Request
from starlette.responses import Response

from game_market_intel.api import bff_http_common as common
from game_market_intel.api.bff_direct_research_http import (
    MAX_RESEARCH_BODY_BYTES,
    ResearchOperation,
    _with_disconnect,
    read_research_body,
    validate_json_body,
)

if TYPE_CHECKING:
    from test_bff_direct_research_runtime import selected_request
else:
    from tests.unit.test_bff_direct_research_runtime import selected_request


@pytest.mark.parametrize(
    "body",
    [
        b"",
        b"[]",
        b"null",
        b"{}{}",
        b'{"game_name":"x","game_\\u006eame":"y"}',
        b'{"a":NaN}',
        b'{"a":Infinity}',
        b'{"a":-Infinity}',
        b'{"a":1e999}',
        b'{"a":"\\ud800"}',
        b'{"a":1,}',
        b'{"a":"\\x00"}',
        b"\xef\xbb\xbf{}",
        b'{"a":"\xff"}',
        b'{"a":' + b"[" * 32 + b"0" + b"]" * 32 + b"}",
        b'{"a":[' + b"0," * 4095 + b"0]}",
    ],
)
def test_bad_json_rejected_before_model(body: bytes) -> None:
    with pytest.raises(common.RejectedRequest) as rejected:
        validate_json_body(body, "search")
    assert rejected.value.status == 400


def test_exact_full_body_limit_and_literal_braces_in_string() -> None:
    body = b'{"game_name":"Synthetic Quest"}'
    padded = body + b" " * (MAX_RESEARCH_BODY_BYTES - len(body))
    assert validate_json_body(padded, "search").game_name == "Synthetic Quest"  # type: ignore[union-attr]
    with pytest.raises(common.RejectedRequest) as rejected:
        validate_json_body(padded + b" ", "search")
    assert rejected.value.status == 413
    assert validate_json_body(b'{"game_name":"{[}"}', "search")


def test_combined_legal_json_array_preserves_tuple_semantics() -> None:
    request = validate_json_body(
        json.dumps(selected_request("combined")).encode(), "combined"
    )
    assert type(request.member_source_references) is tuple  # type: ignore[union-attr]
    assert len(request.member_source_references) == 2  # type: ignore[union-attr]


@pytest.mark.parametrize(
    "operation",
    [
        "search",
        "prepare_trial",
        "igdb",
        "wikidata",
        "combined",
        "steam",
        "feedback",
        "available",
    ],
)
@pytest.mark.parametrize(
    "key",
    [
        "owner",
        "user_id",
        "session_id",
        "model",
        "prompt",
        "url",
        "report_id",
        "saved_at",
        "parent_report_id",
        "refinement_note",
        "provider",
        "budget",
        "raw_html",
    ],
)
def test_request_models_reject_injected_scope(
    operation: ResearchOperation, key: str
) -> None:
    payload: dict[str, object] = (
        {"game_name": "Synthetic Quest"}
        if operation == "search"
        else {"selection": selected_request("combined")}
        if operation == "available"
        else {"igdb_id": 1950, "selected_title": "Synthetic Quest", "language": "en"}
        if operation == "prepare_trial"
        else selected_request(operation)
    )
    payload[key] = "injected"
    with pytest.raises(common.RejectedRequest):
        validate_json_body(json.dumps(payload).encode(), operation)


def test_body_reader_chunked_length_and_single_receive_owner() -> None:
    async def run() -> None:
        body = b'{"game_name":"Synthetic Quest"}'
        chunks = iter((body[:10], body[10:]))
        calls = 0

        async def receive() -> dict[str, object]:
            nonlocal calls
            calls += 1
            return {
                "type": "http.request",
                "body": next(chunks),
                "more_body": calls == 1,
            }

        request = Request({"type": "http"}, receive)
        await read_research_body(request, len(body), "search")
        assert calls == 2

    asyncio.run(run())


def test_complete_body_deadline_uses_unchanged_five_seconds() -> None:
    async def run() -> None:
        cleaned = False

        async def receive() -> dict[str, object]:
            nonlocal cleaned
            try:
                await asyncio.Event().wait()
            finally:
                cleaned = True
            return {"type": "http.request", "body": b""}

        assert common.BODY_DEADLINE_SECONDS == 5
        with pytest.raises(common.RejectedRequest) as rejected:
            await read_research_body(Request({"type": "http"}, receive), None, "search")
        assert rejected.value.status == 408 and cleaned

    asyncio.run(run())


def test_disconnect_cancels_and_awaits_source_cleanup() -> None:
    # The disconnect owner starts only after full-body processing.
    async def run() -> None:
        started, disconnect = asyncio.Event(), asyncio.Event()
        cleaned = False
        receives = 0

        async def receive() -> dict[str, object]:
            nonlocal receives
            receives += 1
            await disconnect.wait()
            return {"type": "http.disconnect"}

        async def operation() -> Response:
            nonlocal cleaned
            started.set()
            try:
                await asyncio.Event().wait()
            finally:
                await asyncio.sleep(0)
                cleaned = True
            return Response()

        task = asyncio.create_task(
            _with_disconnect(Request({"type": "http"}, receive), operation)
        )
        await started.wait()
        disconnect.set()
        with pytest.raises(Exception):
            await task
        assert cleaned and receives == 1

    asyncio.run(run())
