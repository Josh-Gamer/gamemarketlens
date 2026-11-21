"""Mock-only one-use web I/O, authority, timeout and uncertain-record checks."""

from __future__ import annotations

import asyncio
import hashlib
import json
from collections.abc import AsyncIterator
from typing import TYPE_CHECKING

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.sources.official_web_projection import (
    WebExtractSnapshot,
    WebSearchSnapshot,
)
from game_market_intel.sources.official_web_request import (
    WEB_EXTRACT_BYTES,
    WEB_SEARCH_BYTES,
)
from game_market_intel.sources.official_web_source import (
    OfficialWebExecutionExpired,
    OfficialWebSource,
    OfficialWebSourceError,
    OfficialWebTransportError,
    WebObservation,
    WebRequest,
    WebResponseObservation,
)

if TYPE_CHECKING:
    from test_official_web_projection import NOW, discovery, search
else:
    from tests.unit.test_official_web_projection import NOW, discovery, search


class Probe:
    def __init__(self, request: WebRequest | None = None) -> None:
        self.request = request or search()
        self.events: list[str] = []
        self.observations: list[WebObservation] = []
        self.calls: list[httpx.Request] = []
        self.tick = 0.0
        self.deadline = 60.0
        self.http_error: BaseException | None = None
        self.dispatch_error: BaseException | None = None
        self.observe_error: BaseException | None = None
        self.check_error: BaseException | None = None
        self.advance_at_http = 0.0
        self.response = httpx.Response(
            200, json={"query": search().query, "results": [], "usage": {"credits": 1}}
        )

    def check(self, request: WebRequest) -> None:
        assert request == self.request
        self.events.append("check")
        if self.check_error:
            raise self.check_error

    async def dispatch(self, request: WebRequest) -> None:
        assert request == self.request
        self.events.append("dispatch")
        if self.dispatch_error:
            raise self.dispatch_error

    async def observe(self, observation: WebObservation) -> None:
        self.events.append("observe")
        if self.observe_error:
            raise self.observe_error
        self.observations.append(observation)

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.events.append("http")
        self.calls.append(request)
        self.tick += self.advance_at_http
        if self.http_error:
            raise self.http_error
        return self.response

    def source(self) -> OfficialWebSource:
        return OfficialWebSource(
            self.request,
            api_key=SecretStr("synthetic-not-a-provider-key"),
            deadline=self.deadline,
            check=self.check,
            before_dispatch=self.dispatch,
            on_response=self.observe,
            synthetic=True,
            transport=httpx.MockTransport(self.handle),
            utc_clock=lambda: NOW,
            clock=lambda: self.tick,
        )


@pytest.mark.parametrize("omit_phrase_quotes", (False, True))
def test_search_dispatch_and_observation_precede_result_and_cannot_replay(
    omit_phrase_quotes: bool,
) -> None:
    probe = Probe()
    if omit_phrase_quotes:
        probe.response = httpx.Response(
            200,
            json={
                "query": search().query.replace('"', ""),
                "results": [],
                "usage": {"credits": 1},
            },
        )
    source = probe.source()
    result = asyncio.run(source.acquire())
    assert isinstance(result, WebSearchSnapshot)
    assert result.usage.cost_settled is False
    assert probe.events.index("dispatch") < probe.events.index("http")
    assert probe.events.index("http") < probe.events.index("observe")
    call = probe.calls[0]
    assert call.method == "POST"
    assert str(call.url) == "https://api.tavily.com/search"
    assert json.loads(call.content) == probe.request.parameters
    assert call.headers["authorization"] == "Bearer synthetic-not-a-provider-key"
    assert probe.observations[0].body_complete
    assert source.pending_observation is None
    with pytest.raises(ValueError, match="cannot be replayed"):
        asyncio.run(source.acquire())
    assert len(probe.calls) == 1


def test_extract_partial_is_returned_without_retrying_failed_page() -> None:
    request = discovery().extraction((0, 1))
    probe = Probe(request)
    probe.response = httpx.Response(
        200,
        json={
            "results": [{"url": request.pages[0].url, "raw_content": "Useful text."}],
            "failed_results": [{"url": request.pages[1].url, "error": "Unavailable"}],
            "usage": {"credits": 0},
        },
    )
    result = asyncio.run(probe.source().acquire())
    assert isinstance(result, WebExtractSnapshot)
    assert [p.status for p in result.pages] == ["extracted", "provider_failed"]
    assert len(probe.calls) == 1
    assert str(probe.calls[0].url) == "https://api.tavily.com/extract"
    assert json.loads(probe.calls[0].content) == request.parameters
    assert not result.usage.cost_settled


def test_extract_one_large_page_keeps_sibling_and_original_usage_receipt() -> None:
    request = discovery().extraction((0, 1))
    probe = Probe(request)
    probe.response = httpx.Response(
        200,
        json={
            "results": [
                {"url": request.pages[1].url, "raw_content": "Independent news."},
                {"url": request.pages[0].url, "raw_content": "x" * 262_145},
            ],
            "failed_results": [],
            "request_id": "extract-isolated-1",
            "usage": {"credits": 1},
        },
    )
    result = asyncio.run(probe.source().acquire())
    assert isinstance(result, WebExtractSnapshot)
    assert [row.status for row in result.pages] == ["invalid_content", "extracted"]
    assert result.pages[0].excerpt is None
    assert result.pages[1].excerpt == "Independent news."
    assert len(probe.calls) == len(probe.observations) == 1
    observation = probe.observations[0]
    assert isinstance(observation, WebResponseObservation)
    receipt = observation.receipt
    assert receipt.request_id == "extract-isolated-1"
    assert receipt.response_sha256 == hashlib.sha256(probe.response.content).hexdigest()
    assert result.response_sha256 == receipt.response_sha256
    assert receipt.response_bytes == len(probe.response.content)
    assert result.usage == receipt.usage
    assert receipt.usage.reported_credits == 1 and not receipt.usage.cost_settled


@pytest.mark.parametrize(
    ("status", "code"),
    (
        (302, "web_response_invalid"),
        (400, "web_request_rejected"),
        (401, "web_permission"),
        (403, "web_permission"),
        (422, "web_request_rejected"),
        (429, "web_rate_limited"),
        (432, "web_allowance"),
        (433, "web_allowance"),
        (434, "web_rate_limited"),
        (503, "web_upstream"),
    ),
)
def test_source_failures_do_not_follow_redirects_retry_or_leak_body(
    status: int, code: str
) -> None:
    probe = Probe()
    probe.response = httpx.Response(
        status,
        headers={"location": "https://other.example.com", "content-type": "text/plain"},
        content=b"PRIVATE_UPSTREAM_DETAIL",
    )
    with pytest.raises(OfficialWebSourceError) as failure:
        asyncio.run(probe.source().acquire())
    assert str(failure.value) == code
    assert len(probe.calls) == 1
    assert probe.observations[0].status_code == status
    assert not probe.observations[0].body_complete


@pytest.mark.parametrize("where", ("check", "dispatch", "observe"))
def test_accounting_failure_is_not_supplier_failure(where: str) -> None:
    probe = Probe()
    error = httpx.ReadTimeout("Synthetic authority failure")
    setattr(probe, where + "_error", error)
    source = probe.source()
    with pytest.raises(RuntimeError if where == "check" else httpx.ReadTimeout):
        asyncio.run(source.acquire())
    assert len(probe.calls) == (1 if where == "observe" else 0)
    if where == "observe":
        assert source.pending_observation is not None
        assert source.pending_observation.body_complete


@pytest.mark.parametrize("where", ("dispatch", "http", "observe"))
def test_external_cancellation_is_not_source_absence_or_zero_cost(where: str) -> None:
    probe = Probe()
    setattr(probe, where + "_error", asyncio.CancelledError())
    source = probe.source()
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(source.acquire())
    with pytest.raises(ValueError, match="cannot be replayed"):
        asyncio.run(source.acquire())
    assert len(probe.calls) == (0 if where == "dispatch" else 1)
    assert bool(source.pending_observation) == (where == "observe")


def test_no_response_timeout_keeps_uncertainty_and_redacts_request_detail() -> None:
    probe = Probe()
    probe.http_error = httpx.ConnectTimeout("PRIVATE_URL_AND_CREDENTIAL")
    with pytest.raises(OfficialWebTransportError) as failure:
        asyncio.run(probe.source().acquire())
    assert str(failure.value) == "web_timeout"
    assert len(probe.calls) == 1
    assert probe.observations == []


@pytest.mark.parametrize("expired", (False, True))
def test_supplier_timeout_and_execution_expiry_are_distinct(expired: bool) -> None:
    probe = Probe()
    probe.advance_at_http = 11
    if expired:
        probe.deadline = 5
    source = probe.source()
    expected = OfficialWebExecutionExpired if expired else OfficialWebSourceError
    with pytest.raises(expected):
        asyncio.run(source.acquire())
    assert len(probe.calls) == 1
    if expired:
        assert source.pending_observation is not None
        assert probe.observations == []
    else:
        assert probe.observations[0].status_code == 200


class OversizedBody(httpx.AsyncByteStream):
    def __init__(self, maximum: int) -> None:
        self.maximum = maximum

    async def __aiter__(self) -> AsyncIterator[bytes]:
        yield b"x" * (self.maximum + 1)


@pytest.mark.parametrize("extract", (False, True))
def test_stream_limit_is_enforced_without_content_length(extract: bool) -> None:
    probe = Probe(discovery().extraction((0,)) if extract else search())
    maximum = WEB_EXTRACT_BYTES if extract else WEB_SEARCH_BYTES
    probe.response = httpx.Response(
        200,
        headers={"content-type": "application/json"},
        stream=OversizedBody(maximum),
    )
    with pytest.raises(OfficialWebSourceError, match="web_response_invalid"):
        asyncio.run(probe.source().acquire())
    assert not probe.observations[0].body_complete
    assert probe.observations[0].received_bytes == maximum + 1
    assert len(probe.calls) == 1


def test_oversized_extract_keeps_unacknowledged_receipt() -> None:
    probe = Probe(discovery().extraction((0,)))
    probe.response = httpx.Response(
        200,
        headers={"content-type": "application/json"},
        stream=OversizedBody(WEB_EXTRACT_BYTES),
    )
    probe.observe_error = TimeoutError("synthetic observation not acknowledged")
    source = probe.source()
    with pytest.raises(TimeoutError, match="not acknowledged"):
        asyncio.run(source.acquire())
    receipt = source.pending_observation
    assert receipt is not None
    assert receipt.received_bytes == WEB_EXTRACT_BYTES + 1
    assert not receipt.body_complete
    assert probe.observations == []
    with pytest.raises(ValueError, match="cannot be replayed"):
        asyncio.run(source.acquire())
    assert len(probe.calls) == 1


def test_expired_execution_is_rejected_before_dispatch() -> None:
    probe = Probe()
    probe.deadline = 0
    with pytest.raises(OfficialWebExecutionExpired):
        asyncio.run(probe.source().acquire())
    assert probe.calls == []
    assert "dispatch" not in probe.events
