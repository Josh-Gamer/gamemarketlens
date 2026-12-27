"""Synthetic HTTPX error frames only, with no provider or application data."""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import AsyncIterator
from types import SimpleNamespace

import httpx
import pytest

from game_market_intel.services import experiment_panel_error as errors

_JSON = ("content-type", "application/json; charset=utf-8")
_FRAME = b'{"error":{"type":"server_error","code":"invalid_json_schema"}}'
_OK = ("parsed", "server_error", "invalid_json_schema")
_NA = ("unavailable",) * 3


class _Stream(httpx.AsyncByteStream):
    def __init__(self, *parts: bytes | Exception) -> None:
        self.parts = parts
        self.pulls = 0

    async def __aiter__(self) -> AsyncIterator[bytes]:
        for part in self.parts:
            self.pulls += 1
            if isinstance(part, Exception):
                raise part
            yield part


def _response(
    stream: httpx.AsyncByteStream, length: int, status: int = 500
) -> httpx.Response:
    return httpx.Response(
        status,
        headers=[
            _JSON,
            ("content-length", str(length)),
            ("content-encoding", "identity"),
        ],
        stream=stream,
    )


def _run(response: httpx.Response) -> tuple[str, str, str]:
    result = asyncio.run(
        errors.classify_error(response, time.monotonic() + 3, lambda: True)
    )
    assert errors.sanitize_labels(result) == result
    with pytest.raises(httpx.ResponseNotRead):
        _ = response.content
    return result


@pytest.mark.parametrize(
    ("status", "kind", "code"),
    [
        (500, "server_error", "server_error"),
        (429, "rate_limit_error", "rate_limit_exceeded"),
        (400, "invalid_request_error", "context_length_exceeded"),
        (400, "invalid_request_error", "invalid_json_schema"),
        (400, "invalid_request_error", "invalid_value"),
        (429, "api_error", "insufficient_quota"),
        (404, "api_error", "model_not_found"),
    ],
)
def test_allowlisted_fields_only(
    status: int, kind: str, code: str, caplog: pytest.LogCaptureFixture
) -> None:
    error = {"type": kind, "code": code, "message": "synthetic-opaque"}
    body = json.dumps({"error": error}).encode()
    stream = _Stream(body[:3], body[3:])
    response = _response(stream, len(body), status)
    assert _run(response) == ("parsed", kind, code)
    assert _run(response) == _NA
    assert stream.pulls == 2
    assert "synthetic-opaque" not in caplog.text


@pytest.mark.parametrize("size", [4095, 4096, 4097])
def test_byte_cap_and_no_extra_pull(size: int) -> None:
    frame = _FRAME.ljust(size)
    stream = _Stream(frame[:7], frame[7:], AssertionError("extra pull"))
    result = _run(_response(stream, len(frame)))
    if size > 4096:
        assert result == ("oversize", "unavailable", "unavailable")
        assert stream.pulls == 0
    else:
        assert result == _OK
        assert stream.pulls == 2


@pytest.mark.parametrize(
    ("headers", "state"),
    [
        ([_JSON], "length_missing"),
        ([_JSON, ("content-length", "0")], "incomplete"),
        ([_JSON, ("content-length", "+2")], "length_invalid"),
        ([_JSON, ("content-length", "2, 2")], "length_invalid"),
        ([_JSON, ("content-length", "9" * 5000)], "oversize"),
        ([_JSON, ("content-length", "3"), ("content-length", "3")], "length_invalid"),
        (
            [_JSON, ("content-length", "3"), ("transfer-encoding", "chunked")],
            "length_invalid",
        ),
        ([_JSON, ("content-length", "3"), ("content-encoding", "gzip")], "encoding"),
        (
            [_JSON, ("content-encoding", "identity"), ("content-encoding", "br")],
            "encoding",
        ),
        ([_JSON, _JSON], "media_type"),
        ([("content-type", "text/html")], "media_type"),
        ([("content-type", "application/json;charset=utf-16")], "media_type"),
    ],
)
def test_unsafe_framing_never_read(headers: list[tuple[str, str]], state: str) -> None:
    stream = _Stream(AssertionError("unexpected read"))
    assert _run(httpx.Response(500, headers=headers, stream=stream)) == (
        state,
        "unavailable",
        "unavailable",
    )
    assert stream.pulls == 0


@pytest.mark.parametrize("status", [200, 302, 500])
def test_closed_or_non_error_is_untouched(status: int) -> None:
    stream = _Stream(_FRAME)
    response = _response(stream, len(_FRAME), status)
    if status == 500:
        asyncio.run(response.aclose())
    assert _run(response) == _NA
    assert stream.pulls == 0


@pytest.mark.parametrize(
    ("body", "state"),
    [
        (_FRAME[:-1], "invalid_json"),
        (_FRAME + b"{}", "invalid_json"),
        (_FRAME + b"\x00", "invalid_json"),
        (b'{"error":{},"error":{}}', "invalid_json"),
        (b'{"error":{"code":"server_error","\\u0063ode":null}}', "invalid_json"),
        (b'{"error":{},"unused":{"x":1,"x":2}}', "invalid_json"),
        (b'{"error":{"type":"\xff"}}', "invalid_json"),
        (b'{"error":{"x":NaN}}', "invalid_json"),
        (b'{"error":{"x":-Infinity}}', "invalid_json"),
        (b'{"error":{"x":Infinity}}', "invalid_json"),
        (b'{"error":{"x":"\n"}}', "invalid_json"),
        (b'{"error":[]}', "invalid_envelope"),
        (b"[]", "invalid_envelope"),
        (b'{"type":"server_error"}', "invalid_envelope"),
    ],
)
def test_no_partial_or_ambiguous_parse(body: bytes, state: str) -> None:
    result = _run(_response(_Stream(body), len(body)))
    assert result == (state, "unavailable", "unavailable")


@pytest.mark.parametrize(
    ("fields", "kind", "code"),
    [
        ({}, "missing", "missing"),
        ({"type": "api_error", "code": None}, "api_error", "missing"),
        ({"type": "invalid_value", "code": "api_error"}, "other", "other"),
        ({"type": "synthetic", "code": "synthetic"}, "other", "other"),
        ({"type": [], "code": True}, "invalid", "invalid"),
        ({"type": "server_error\n", "code": ""}, "invalid", "invalid"),
    ],
)
def test_field_categories(fields: dict[str, object], kind: str, code: str) -> None:
    body = json.dumps({"error": fields}).encode()
    assert _run(_response(_Stream(body), len(body))) == ("parsed", kind, code)


@pytest.mark.parametrize(
    ("tail", "state"),
    [
        (b"", "incomplete"),
        (b"xy", "length_invalid"),
        (httpx.ReadTimeout("synthetic-opaque"), "timeout"),
        (httpx.ReadError("synthetic-opaque"), "interrupted"),
        (RuntimeError("synthetic-opaque"), "interrupted"),
    ],
)
def test_ignore_parseable_prefix_on_failure(
    tail: bytes | Exception, state: str, caplog: pytest.LogCaptureFixture
) -> None:
    result = _run(_response(_Stream(_FRAME, tail), len(_FRAME) + 1))
    assert result == (state, "unavailable", "unavailable")
    assert "synthetic-opaque" not in caplog.text


@pytest.mark.parametrize("end", [0.0, float("nan"), float("inf")])
def test_no_read_outside_deadline(end: float) -> None:
    stream = _Stream(_FRAME)
    result = asyncio.run(
        errors.classify_error(_response(stream, len(_FRAME)), end, lambda: True)
    )
    assert result[0] == "timeout"
    assert stream.pulls == 0


def test_expiry_during_parse(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = iter([0, 0, 0, 1])
    monkeypatch.setattr(errors, "time", SimpleNamespace(monotonic=clock.__next__))
    response = _response(_Stream(_FRAME), len(_FRAME))
    assert (
        asyncio.run(errors.classify_error(response, 1.0, lambda: True))[0] == "timeout"
    )


class _Blocked(httpx.AsyncByteStream):
    def __init__(self) -> None:
        self.waiting = asyncio.Event()

    async def __aiter__(self) -> AsyncIterator[bytes]:
        self.waiting.set()
        await asyncio.Event().wait()
        yield _FRAME


def test_wait_uses_original_deadline_and_cancellation_propagates() -> None:
    async def exercise() -> None:
        stream = _Blocked()
        result = await errors.classify_error(
            _response(stream, len(_FRAME)), time.monotonic() + 0.05, lambda: True
        )
        assert stream.waiting.is_set() and result[0] == "timeout"
        stream = _Blocked()
        job = asyncio.create_task(
            errors.classify_error(
                _response(stream, len(_FRAME)), time.monotonic() + 5, lambda: True
            )
        )
        await asyncio.wait_for(stream.waiting.wait(), 1)
        job.cancel()
        with pytest.raises(asyncio.CancelledError):
            await job

    asyncio.run(exercise())


def test_untrusted_diagnostics_cannot_supply_free_text() -> None:
    class Forged(str):
        def __hash__(self) -> int:
            raise AssertionError("untrusted method invoked")

    value: object
    for value in (
        list[str](),
        _OK[:2],
        (*_OK, "synthetic"),
        ("synthetic", "unavailable", "unavailable"),
        ("timeout", "server_error", "server_error"),
        ("parsed", "api_error", "synthetic"),
        ("parsed", Forged("api_error"), "server_error"),
        ("parsed", "unavailable", "missing"),
    ):
        assert errors.sanitize_labels(value) == _NA
