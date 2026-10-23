"""Offline transport boundaries; no current route or live C adoption is implied."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import httpx
import pytest

from game_market_intel.research_reports.collection_receipt import CollectionObservation
from game_market_intel.research_reports.news_collection_completion import (
    NewsCollectionReceipt,
)
from game_market_intel.sources.steam_news import NEWS_BYTES, SteamNewsRequest
from game_market_intel.sources.steam_news_source import (
    NEWS_ENDPOINT,
    SteamNewsSource,
    SteamNewsSourceError,
)

NOW = datetime(2030, 1, 30, tzinfo=UTC)
REQUEST = SteamNewsRequest(
    subject_id="target",
    steam_app_id=123,
    window_start=NOW - timedelta(days=90),
    window_end=NOW,
)
BODY = json.dumps({"appnews": {"appid": 123, "newsitems": []}}).encode()


class Probe:
    def __init__(self) -> None:
        self.events: list[str] = []
        self.requests: list[httpx.Request] = []
        self.observations: list[CollectionObservation] = []
        self.deny_at: int | None = None
        self.checks = 0
        self.dispatch_error: Exception | None = None
        self.observe_error: Exception | None = None
        self.response = httpx.Response(
            200, content=BODY, headers={"content-type": "application/json"}
        )

    def check(self, request: SteamNewsRequest) -> None:
        assert request == REQUEST
        self.checks += 1
        self.events.append("check")
        if self.checks == self.deny_at:
            raise PermissionError("Exact current source authority is unavailable.")

    async def dispatch(self, request: SteamNewsRequest) -> None:
        assert request == REQUEST
        self.events.append("dispatch")
        if self.dispatch_error:
            raise self.dispatch_error

    async def observe(self, value: CollectionObservation) -> None:
        self.events.append("observe")
        if self.observe_error:
            raise self.observe_error
        self.observations.append(value)

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.events.append("http")
        self.requests.append(request)
        return self.response

    def source(self) -> SteamNewsSource:
        return SteamNewsSource(
            REQUEST,
            check=self.check,
            before_dispatch=self.dispatch,
            on_response=self.observe,
            synthetic=True,
            transport=httpx.MockTransport(self.handle),
            utc_clock=lambda: NOW,
        )


def test_fixed_keyless_request_observation_and_no_transport_replay() -> None:
    probe = Probe()
    source = probe.source()
    result = asyncio.run(source.acquire())
    assert result.request == REQUEST and result.items == ()
    assert probe.events == ["check", "dispatch", "check", "http", "observe", "check"]
    wire = probe.requests[0]
    assert wire.method == "GET" and str(wire.url).split("?")[0] == NEWS_ENDPOINT
    assert dict(wire.url.params) == {
        "appid": "123",
        "count": "5",
        "maxlength": "1200",
        "enddate": str(int(NOW.timestamp()) + 1),
    }
    assert wire.content == b""
    assert wire.headers["accept-encoding"] == "identity"
    assert "authorization" not in wire.headers and "cookie" not in wire.headers
    assert 0 < wire.extensions["timeout"]["read"] <= 8
    observed = probe.observations[0]
    assert observed.status_code == 200 and observed.body_complete
    assert observed.received_bytes == len(BODY)
    with pytest.raises(ValueError, match="cannot be replayed"):
        asyncio.run(source.acquire())
    assert len(probe.requests) == 1


@pytest.mark.parametrize("deny_at, sent", [(1, 0), (2, 0), (3, 1)])
def test_current_authority_before_dispatch_after_queue_and_before_release(
    deny_at: int,
    sent: int,
) -> None:
    probe = Probe()
    probe.deny_at = deny_at
    with pytest.raises(PermissionError):
        asyncio.run(probe.source().acquire())
    assert len(probe.requests) == sent
    if sent:
        assert probe.observations[0].body_complete


def test_synthetic_requires_mock_before_any_network() -> None:
    probe = Probe()
    with pytest.raises(ValueError, match="explicit mock"):
        SteamNewsSource(
            REQUEST,
            check=probe.check,
            before_dispatch=probe.dispatch,
            on_response=probe.observe,
            synthetic=True,
        )
    assert probe.events == []


@pytest.mark.parametrize("stage", ["dispatch", "observe"])
@pytest.mark.parametrize("error_type", [RuntimeError, TimeoutError])
def test_journal_failures_propagate_without_source_failure_reclassification(
    stage: str,
    error_type: type[Exception],
) -> None:
    probe = Probe()
    error = error_type("Synthetic journal unavailable")
    if stage == "dispatch":
        probe.dispatch_error = error
    else:
        probe.observe_error = error
    source = probe.source()
    with pytest.raises(error_type) as failure:
        asyncio.run(source.acquire())
    assert failure.value is error
    assert len(probe.requests) == (1 if stage == "observe" else 0)
    with pytest.raises(ValueError, match="cannot be replayed"):
        asyncio.run(source.acquire())


@pytest.mark.parametrize(
    "status, code",
    [
        (301, "news_response_invalid"),
        (400, "news_request_rejected"),
        (401, "news_permission"),
        (403, "news_permission"),
        (404, "news_unavailable"),
        (429, "news_rate_limited"),
        (503, "news_upstream"),
    ],
)
def test_http_failures_no_redirect_or_retry_and_no_body_exposure(
    status: int,
    code: str,
) -> None:
    probe = Probe()
    probe.response = httpx.Response(
        status,
        content=b"private provider diagnostic",
        headers={"location": "https://127.0.0.1/private"},
    )
    with pytest.raises(SteamNewsSourceError) as failure:
        asyncio.run(probe.source().acquire())
    assert str(failure.value) == code
    assert len(probe.requests) == 1
    assert probe.observations[0].status_code == status
    assert not probe.observations[0].body_complete
    assert probe.observations[0].received_bytes == 0


@pytest.mark.parametrize("case", ["type", "encoding", "oversized", "invalid-json"])
def test_bounded_response_and_incomplete_observations(case: str) -> None:
    probe = Probe()
    content = BODY
    headers = {"content-type": "application/json"}
    if case == "type":
        headers["content-type"] = "text/html"
    elif case == "encoding":
        headers["content-encoding"] = "unsupported"
    elif case == "oversized":
        content = b"x" * (NEWS_BYTES + 1)
    else:
        content = b"private malformed response"
    probe.response = httpx.Response(200, content=content, headers=headers)
    with pytest.raises(SteamNewsSourceError, match="news_response_invalid"):
        asyncio.run(probe.source().acquire())
    observed = probe.observations[0]
    assert observed.body_complete == (case == "invalid-json")
    assert observed.received_bytes == (
        len(content) if case in {"oversized", "invalid-json"} else 0
    )


@pytest.mark.parametrize("timeout", [False, True])
def test_network_failure_keeps_dispatched_request_without_return_receipt(
    timeout: bool,
) -> None:
    probe = Probe()

    def fail(request: httpx.Request) -> httpx.Response:
        probe.requests.append(request)
        error = httpx.ReadTimeout if timeout else httpx.ConnectError
        raise error("private transport diagnostics")

    source = SteamNewsSource(
        REQUEST,
        check=probe.check,
        before_dispatch=probe.dispatch,
        on_response=probe.observe,
        synthetic=True,
        transport=httpx.MockTransport(fail),
        utc_clock=lambda: NOW,
    )
    with pytest.raises(SteamNewsSourceError) as failure:
        asyncio.run(source.acquire())
    assert str(failure.value) == ("news_timeout" if timeout else "news_upstream")
    assert len(probe.requests) == 1 and probe.observations == []


class InterruptedBody(httpx.AsyncByteStream):
    def __init__(self, error_type: type[httpx.HTTPError]) -> None:
        self.error_type = error_type
        self.closed = False

    async def __aiter__(self) -> AsyncIterator[bytes]:
        yield b"x" * 8192
        raise self.error_type("Synthetic interrupted response body")

    async def aclose(self) -> None:
        self.closed = True


@pytest.mark.parametrize("error_type", [httpx.ReadError, httpx.RemoteProtocolError])
def test_interrupted_200_body_keeps_known_observation_and_ordinary_failure(
    error_type: type[httpx.HTTPError],
) -> None:
    probe = Probe()
    stream = InterruptedBody(error_type)
    probe.response = httpx.Response(
        200, stream=stream, headers={"content-type": "application/json"}
    )
    source = probe.source()
    with pytest.raises(SteamNewsSourceError) as failure:
        asyncio.run(source.acquire())
    assert failure.value.code == "news_response_invalid"
    assert stream.closed and len(probe.requests) == 1
    assert len(probe.observations) == 1
    observed = probe.observations[0]
    assert observed.status_code == 200 and not observed.body_complete
    assert observed.received_bytes == 8192
    receipt = (
        NewsCollectionReceipt(source_sha256="a" * 64, updated_at=NOW)
        .advance("dispatched", NOW)
        .advance("returned", NOW, observation=observed)
        .advance("settled", NOW)
        .fail(failure.value.code, NOW)
    )
    assert receipt.outcome is not None and receipt.outcome.kind == "ordinary_failure"
    assert receipt.outcome.reason == "news_response_invalid"
    with pytest.raises(ValueError, match="cannot be replayed"):
        asyncio.run(source.acquire())
    assert len(probe.requests) == 1


def test_interrupted_body_observation_failure_is_not_ordinary_coverage_loss() -> None:
    probe = Probe()
    stream = InterruptedBody(httpx.ReadError)
    probe.response = httpx.Response(
        200, stream=stream, headers={"content-type": "application/json"}
    )
    error = RuntimeError("Synthetic journal unavailable")
    probe.observe_error = error
    source = probe.source()
    with pytest.raises(RuntimeError) as failure:
        asyncio.run(source.acquire())
    assert failure.value is error
    assert stream.closed and len(probe.requests) == 1 and not probe.observations
    with pytest.raises(ValueError, match="cannot be replayed"):
        asyncio.run(source.acquire())
    assert len(probe.requests) == 1


class WaitingBody(httpx.AsyncByteStream):
    def __init__(self) -> None:
        self.entered = asyncio.Event()
        self.closed = False

    async def __aiter__(self) -> AsyncIterator[bytes]:
        yield b"x" * 8192
        self.entered.set()
        await asyncio.Event().wait()

    async def aclose(self) -> None:
        self.closed = True


def test_cancelled_stream_closes_and_preserves_partial_observation() -> None:
    async def scenario() -> None:
        probe = Probe()
        stream = WaitingBody()
        probe.response = httpx.Response(
            200, stream=stream, headers={"content-type": "application/json"}
        )
        task = asyncio.create_task(probe.source().acquire())
        await asyncio.wait_for(stream.entered.wait(), 1)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert stream.closed and len(probe.requests) == 1
        assert probe.observations[0].received_bytes == 8192
        assert not probe.observations[0].body_complete

    asyncio.run(scenario())


def test_total_timeout_closes_stream_without_retry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "game_market_intel.sources.steam_news_source.NEWS_SECONDS", 0.02
    )

    async def scenario() -> None:
        probe = Probe()
        stream = WaitingBody()
        probe.response = httpx.Response(
            200, stream=stream, headers={"content-type": "application/json"}
        )
        with pytest.raises(SteamNewsSourceError, match="news_timeout"):
            await probe.source().acquire()
        assert stream.closed and len(probe.requests) == 1
        assert not probe.observations[0].body_complete

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "end", [NOW + timedelta(seconds=1), datetime(2200, 1, 1, tzinfo=UTC)]
)
def test_invalid_wire_window_rejected_before_dispatch(end: datetime) -> None:
    probe = Probe()
    request = SteamNewsRequest(
        subject_id="target",
        steam_app_id=123,
        window_start=end - timedelta(days=1),
        window_end=end,
    )
    source = SteamNewsSource(
        request,
        check=lambda value: None,
        before_dispatch=probe.dispatch,
        on_response=probe.observe,
        synthetic=True,
        transport=httpx.MockTransport(probe.handle),
        utc_clock=lambda: max(NOW, end) if end.year == 2200 else NOW,
    )
    with pytest.raises(SteamNewsSourceError, match="news_request_rejected"):
        asyncio.run(source.acquire())
    assert probe.events == []


def test_queue_consumes_total_budget_without_http_dispatch() -> None:
    probe = Probe()
    ticks = iter((0.0, 9.0))
    source = SteamNewsSource(
        REQUEST,
        check=probe.check,
        before_dispatch=probe.dispatch,
        on_response=probe.observe,
        synthetic=True,
        transport=httpx.MockTransport(probe.handle),
        utc_clock=lambda: NOW,
        clock=lambda: next(ticks),
    )
    with pytest.raises(SteamNewsSourceError, match="news_timeout"):
        asyncio.run(source.acquire())
    assert probe.events == ["check", "dispatch", "check"]
    assert probe.observations == []


def test_observation_and_final_check_cannot_escape_total_budget() -> None:
    probe = Probe()
    tick = [0.0]

    async def observe(value: CollectionObservation) -> None:
        await probe.observe(value)
        tick[0] = 9.0

    source = SteamNewsSource(
        REQUEST,
        check=probe.check,
        before_dispatch=probe.dispatch,
        on_response=observe,
        synthetic=True,
        transport=httpx.MockTransport(probe.handle),
        utc_clock=lambda: NOW,
        clock=lambda: tick[0],
    )
    with pytest.raises(SteamNewsSourceError, match="news_timeout"):
        asyncio.run(source.acquire())
    assert probe.observations[0].body_complete
    assert len(probe.requests) == 1


def test_concurrent_reentry_does_not_dispatch_twice() -> None:
    async def scenario() -> None:
        probe = Probe()
        source = probe.source()
        results = await asyncio.gather(
            source.acquire(), source.acquire(), return_exceptions=True
        )
        assert len(probe.requests) == 1
        assert sum(isinstance(value, ValueError) for value in results) == 1
        assert len(probe.observations) == 1

    asyncio.run(scenario())
