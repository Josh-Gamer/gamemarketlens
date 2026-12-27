"""Unstored blind requests with synthetic SDK and HTTP transport."""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from functools import partial
from typing import Any
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import httpx
import pytest
from openai import APIConnectionError, APITimeoutError
from openai._base_client import AsyncAPIClient
from openai._models import FinalRequestOptions
from openai.resources.responses import AsyncResponses

from game_market_intel.api import bff_study_panel
from game_market_intel.research_reports import automatic_model_lookup, blind_wire
from game_market_intel.research_reports.automatic_model_recovery import (
    RECOVERY_RESPONSE_BYTES,
)
from game_market_intel.services import experiment_panel_wire as panel
from game_market_intel.services.experiment_timing import Wire
from game_market_intel.services.experiment_transmission import (
    _ContactTiming,
    _guard,
    _reason,
)

_NOW = datetime(2026, 1, 1, tzinfo=UTC)
_WIRE = dict(input="synthetic", model="synthetic", background=False, store=False)


def _local_responses(http: httpx.AsyncClient) -> Mock:
    """Use the SDK's serializers with a synthetic client and in-memory HTTP."""
    client = Mock(
        base_url=httpx.URL("https://api.openai.com/v1/"),
        max_retries=0,
        timeout=http.timeout,
        default_query={},
        default_headers={"Content-Type": "application/json"},
        _client=http,
        _idempotency_header=None,
    )
    client._auth_headers.return_value = {}
    client._auth_query.return_value = {}
    client._prepare_url = partial(AsyncAPIClient._prepare_url, client)
    client._build_headers = partial(AsyncAPIClient._build_headers, client)

    async def issue(
        _response: object, options: FinalRequestOptions, **_kwargs: object
    ) -> Mock:
        assert options.method == "post" and options.url == "/responses"
        request = AsyncAPIClient._build_request(client, options)
        assert request.headers["Content-Type"] == "application/json"
        assert int(request.headers["Content-Length"]) == len(request.content)
        try:
            response = await http.send(request, stream=True)
        except blind_wire.BlindWireError as error:
            # As in the SDK, an HTTP request hook failure can be wrapped.
            raise APIConnectionError(request=request) from error
        return Mock(http_response=response, close=response.aclose)

    client.request = AsyncMock(side_effect=issue)
    client.post = partial(AsyncAPIClient.post, client)
    client.responses = AsyncResponses(client)
    return client


@pytest.mark.parametrize("limit", [30, 120])
def test_no_reset_or_double_deduction(limit: int) -> None:
    delay = timedelta(seconds=9)
    end = _NOW + timedelta(seconds=120)
    budget = panel.BlindBudget(_NOW, end, limit)
    assert budget.allowance(_NOW, end + delay) == min(113, limit)
    assert budget.allowance(_NOW + delay, end) == min(102, limit)
    assert budget.allowance(_NOW + delay, end - delay) == min(93, limit)
    # The overall deadline shortens, never extends, the network allowance.
    assert budget.allowance(_NOW, _NOW + timedelta(seconds=37)) == 30
    for stamp in (_NOW - delay, end, end + delay):
        with pytest.raises(PermissionError):
            budget.allowance(stamp, end)
    with pytest.raises(PermissionError):
        budget.allowance(_NOW, _NOW + timedelta(seconds=36.999999))
    for cap in (29.0, 121.0, float("nan")):
        with pytest.raises(ValueError):
            panel.BlindBudget(_NOW, end, cap)


@pytest.mark.parametrize(
    ("elapsed", "valid"),
    [(119.999999, True), (120, False), (120.000001, False), (120.547, False)],
)
def test_total_read_deadline_at_final_fragment(
    elapsed: float, valid: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    clock = Mock(return_value=0.0)

    async def fragments() -> AsyncIterator[bytes]:
        yield b'{"x":'
        clock.return_value = elapsed
        yield b"1}"

    for module in (panel, automatic_model_lookup):
        monkeypatch.setattr(module, "time", Mock(monotonic=clock))
    if valid:
        received = asyncio.run(panel._read(fragments(), 120))
        clock.return_value = 121.0
        assert panel._decode(received) == {"x": 1}
    else:
        with pytest.raises(TimeoutError):
            asyncio.run(panel._read(fragments(), 120))


@pytest.mark.parametrize(
    ("raw", "reason"),
    [
        (b'{"x":42', "response_parse"),
        (b'{"x":0,"x":1}', "response_parse"),
        (b'{"x":NaN}', "response_parse"),
        (b"\xff", "response_encoding"),
        (b"[]", "response_structure"),
        (b"x" * (RECOVERY_RESPONSE_BYTES + 1), "response_size"),
    ],
    ids=["truncated", "duplicate", "nonfinite", "encoding", "shape", "oversize"],
)
def test_separate_content_failures(raw: bytes, reason: str) -> None:
    async def fragments() -> AsyncIterator[bytes]:
        yield raw

    with pytest.raises((panel.ResponseMalformed, panel.ResponseTooLarge)) as failure:
        panel._decode(asyncio.run(panel._read(fragments(), time.monotonic() + 10)))
    assert _reason(failure.value) == reason
    assert not str(failure.value)


@pytest.mark.parametrize(
    ("fault", "expected"),
    [
        ("normal", "ok"),
        ("control", "ok"),
        ("header_wait", "request_timeout"),
        ("headers", "headers_timeout"),
        ("body_wait", "body_timeout"),
        ("status", "provider_status"),
        ("stale", "permission"),
        ("stale_after_connect", "permission"),
        ("stale_after_tls", "permission"),
        ("connect", "connect_timeout"),
        ("body", "response_interrupted"),
        ("bad", "response_parse"),
        ("bad_close", "response_parse"),
        ("bad_close_timeout", "response_parse"),
        ("slow_close", "ok"),
        ("failed_close", "ok"),
        ("size_close", "response_size"),
        ("timeout_close", "body_timeout"),
        ("late_eof", "request_timeout"),
    ],
)
def test_blind_transport_one_post_no_poll(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    fault: str,
    expected: str,
) -> None:
    operation, task, contact = uuid4(), uuid4(), uuid4()
    instant = _NOW + timedelta(seconds=6 if fault == "stale" else 1)
    attempts: list[str] = []
    writes: list[str] = []
    private = "synthetic-private"
    timer = _ContactTiming(24)

    class Stream(httpx.AsyncByteStream):
        async def __aiter__(self) -> AsyncIterator[bytes]:
            assert fault != "status"
            yield b"{"
            if fault == "size_close":
                yield bytes(RECOVERY_RESPONSE_BYTES)
            if fault in ("body_wait", "timeout_close"):
                raise httpx.ReadTimeout(private)
            if fault == "body":
                raise httpx.ReadError(private)
            yield b"{" if fault.startswith("bad") else b"}"
            if fault == "late_eof":
                await asyncio.sleep(2)

        async def aclose(self) -> None:
            if fault in ("slow_close", "timeout_close"):
                await asyncio.sleep(2)
            if fault == "bad_close_timeout":
                raise httpx.ReadTimeout(private)
            if fault in ("failed_close", "size_close", "bad_close"):
                raise httpx.ReadError(private)

    async def respond(request: httpx.Request) -> httpx.Response:
        nonlocal instant
        attempts.append(request.method)
        assert request.url.path == "/v1/responses"
        assert request.headers["X-Client-Request-Id"] == f"gml-study-{operation}"
        deadlines = request.extensions["timeout"]
        assert deadlines["connect"] <= 30 and deadlines["write"] <= 30
        if fault == "control":
            assert 29 < deadlines["read"] <= 30
        elif fault not in ("header_wait", "slow_close", "late_eof", "timeout_close"):
            assert 30 < deadlines["read"] <= 120
        emit = request.extensions["trace"]
        await emit("connection.connect_tcp.started", {"input": private})
        if fault == "connect":
            raise httpx.ConnectTimeout(private)
        await emit("connection.connect_tcp.complete", {})
        protocol = "http11"
        if fault == "stale_after_tls":
            protocol = "http2"
            await emit("connection.start_tls.started", {})
            await emit("connection.start_tls.complete", {})
        if fault in ("stale_after_connect", "stale_after_tls"):
            instant += timedelta(seconds=5)
        await emit(f"{protocol}.send_request_headers.started", {})
        writes.append(request.method)
        await emit(f"{protocol}.send_request_headers.complete", {})
        await emit("http11.receive_response_headers.started", {})
        if fault == "header_wait":
            await asyncio.sleep(2)
        if fault == "headers":
            raise httpx.ReadTimeout(private)
        await emit("http11.receive_response_headers.complete", {})
        await emit("http11.receive_response_body.started", {})
        return httpx.Response(503 if fault == "status" else 200, stream=Stream())

    class Local(httpx.AsyncClient):
        def __init__(self, **kwargs: object) -> None:
            assert kwargs["trust_env"] is False and kwargs["follow_redirects"] is False
            super().__init__(
                transport=httpx.MockTransport(respond),
                event_hooks=kwargs["event_hooks"],  # type: ignore[arg-type]
                trust_env=False,
                follow_redirects=False,
            )

    class Synthetic:
        def __init__(self, **kwargs: Any) -> None:
            self.http = kwargs["http_client"]
            assert isinstance(self.http, Local)
            self.base_url = kwargs["base_url"] + "/"
            self.max_retries = kwargs["max_retries"]
            self.responses = Mock(with_streaming_response=self)

        @asynccontextmanager
        async def create(self, **kwargs: Any) -> AsyncIterator[Mock]:
            try:
                response = await self.http.send(
                    self.http.build_request(
                        "POST",
                        self.base_url + "responses",
                        headers=kwargs["extra_headers"],
                        timeout=kwargs["timeout"],
                    ),
                    stream=True,
                )
            except httpx.TimeoutException as error:
                raise APITimeoutError(request=Mock()) from error
            try:
                yield Mock(http_response=response)
            finally:
                await response.aclose()

    monkeypatch.setattr(httpx, "AsyncClient", Local)
    monkeypatch.setattr(bff_study_panel, "AsyncOpenAI", Synthetic)
    observe = Mock(side_effect=RuntimeError(private))
    with bff_study_panel.open_panel("synthetic", observe) as wire:
        expiry = _NOW + timedelta(seconds=200)
        limit = 30 if fault == "control" else 120
        cap, room = panel.BlindBudget(_NOW, expiry, limit).window(_NOW, expiry)
        assert room == 193
        wire.arm(
            _guard(lambda: instant, _NOW, _NOW, _NOW + timedelta(seconds=60)),
            until=time.monotonic() + room - 4,
            task=task,
            contact=contact,
        )
        fast = fault in ("header_wait", "slow_close", "late_eof", "timeout_close")
        with timer.turn():
            try:
                assert wire.create(operation, _WIRE, 0.4 if fast else cap) == {}
                actual = "ok"
            except Exception as error:
                actual = _reason(error)
            assert actual == expected
            with pytest.raises(PermissionError):
                wire.create(operation, _WIRE, 120)
            with pytest.raises(PermissionError):
                wire.retrieve(uuid4(), private, 5)
    receipt = capsys.readouterr().err
    assert receipt.count("study_blind_wire ") == 1
    assert private not in receipt and private not in repr(timer.samples)
    fields = dict(pair.split("=", 1) for pair in receipt.split()[1:])
    for kind, key in (("task", task), ("operation", operation), ("contact", contact)):
        assert str(key) not in receipt
        assert fields[f"{kind}_tag"] == panel._tag(kind, key)
    if fault == "normal":
        assert fields["outcome"] == "read" and fields["provider_id_state"] == "missing"
    if fault.startswith("bad"):
        assert fields["stage"] == fields["first_stage"] == "parse"
        assert fields["first_reason"] == fields["outcome"] == "response_parse"
    if fault in ("slow_close", "failed_close"):
        assert fields["outcome"] == "read"
        assert fields["first_stage"] == fields["first_reason"] == "-"
    if fault in ("slow_close", "bad_close_timeout"):
        assert fields["cleanup"] == "close_timeout"
    if fault in ("bad_close", "failed_close"):
        assert fields["cleanup"] == "close_error"
    phases = [phase for _, phase, _, _ in timer.samples]
    if fault.startswith("stale"):
        assert not writes and "model_write_headers" not in phases
        assert "model_write_headers=" not in fields["phases_ms"]
        assert fields["stage"] == fields["first_stage"] == "send_fence"
        assert fields["first_reason"] == fields["outcome"] == "permission"
        assert fields["provider_id_state"] == "no_headers"
        if fault == "stale":
            assert not attempts and fields["last_ok"] == "model_fence"
            assert fields["attempt_tag"] == fields["client_tag"] == "-"
            return
        assert fields["last_ok"] == ("tls" if fault == "stale_after_tls" else "connect")
        assert fields["attempt_tag"] != "-" and fields["client_tag"] != "-"
    assert attempts == ["POST"]
    assert "connect" in phases
    if fault == "connect" or fault.startswith("stale"):
        assert not writes and "headers" not in phases
    else:
        assert writes == ["POST"] and "headers" in phases
    if fault == "body":
        assert "body" in phases


def test_wire_diagnostic_failure_is_not_a_business_decision(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(Wire, "finish", Mock(side_effect=RuntimeError()))
    test_blind_transport_one_post_no_poll(monkeypatch, capsys, "normal", "ok")


@pytest.mark.parametrize(
    ("name", "level"),
    [
        ("httpx", logging.INFO),
        ("openai", logging.DEBUG),
        ("openai._base_client", logging.DEBUG),
        ("openai._response", logging.DEBUG),
        ("httpcore.connection", logging.DEBUG),
        ("httpcore.http11", logging.DEBUG),
        ("httpcore.http2", logging.DEBUG),
    ],
)
def test_sensitive_sdk_logging_denied_before_client(
    name: str,
    level: int,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    client = Mock(side_effect=AssertionError)
    monkeypatch.setattr(bff_study_panel, "AsyncOpenAI", client)
    with caplog.at_level(level, logger=name), pytest.raises(PermissionError):
        with bff_study_panel.open_panel("synthetic", None):
            pytest.fail("Unexpected admission")
    client.assert_not_called()


def test_dispatch_lease_and_day_do_not_renew_in_sdk() -> None:
    for checked, delay in (
        (_NOW, 4.0),
        (_NOW.replace(hour=23, minute=59, second=59), 1.0),
        (_NOW, 5.000001),
        (_NOW, -0.000001),
    ):
        until = checked + timedelta(seconds=4 if delay == 4 else 100)
        instant = checked
        guard = _guard(lambda: instant, checked, checked, until)
        guard()
        instant += timedelta(seconds=delay)
        with pytest.raises(PermissionError):
            guard()


def test_setup_pause_cannot_consume_settlement_margin(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clock = Mock(return_value=100.0)
    monkeypatch.setattr(panel, "time", Mock(monotonic=clock))
    sdk = Mock(base_url="https://api.openai.com/v1/", max_retries=0)
    runner = Mock()
    wire = panel.BlindResponses(
        sdk, Mock(follow_redirects=False, trust_env=False), runner
    )
    expiry = _NOW + timedelta(seconds=37)
    allowance = panel.BlindBudget(_NOW, expiry).allowance(_NOW, expiry)
    wire.arm(Mock(), until=clock() + allowance)
    clock.return_value += 4
    with pytest.raises(PermissionError):
        wire.create(uuid4(), _WIRE, allowance)
    runner.run.assert_not_called()


def test_nonblind_sdk_timeout_keeps_its_reason() -> None:
    error = APITimeoutError(request=Mock())
    assert _reason(error) == "timeout"
    error.__cause__ = httpx.ReadTimeout("synthetic")
    assert _reason(error) == "read_timeout"
