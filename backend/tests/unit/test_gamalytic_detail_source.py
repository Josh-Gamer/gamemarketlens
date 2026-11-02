"""Synthetic fixed-endpoint, bounded I/O and uncertain-accounting cases."""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import AsyncIterator, Callable
from datetime import UTC, datetime
from decimal import Decimal

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.research_reports.collection_receipt import CollectionObservation
from game_market_intel.sources.gamalytic_detail import (
    GAMALYTIC_DETAIL_BYTES,
    GamalyticDetailRequest,
    GamalyticDetailSnapshot,
)
from game_market_intel.sources.gamalytic_detail_source import (
    GAMALYTIC_DETAIL_ENDPOINT,
    GamalyticDetailSource,
    GamalyticDetailSourceError,
    GamalyticDetailTransportError,
)

NOW = datetime(2026, 10, 26, tzinfo=UTC)
REQUEST = GamalyticDetailRequest(subject_id="target", steam_app_id=12345)
KEY = SecretStr("synthetic-not-a-provider-credential")
BODY = json.dumps(
    {
        "steamId": "12345",
        "itemType": "game",
        "name": "Synthetic Climber",
        "copiesSold": 12,
        "owners": 20,
    }
).encode()


class Probe:
    def __init__(self, request: GamalyticDetailRequest = REQUEST) -> None:
        self.request = request
        self.events: list[str] = []
        self.requests: list[httpx.Request] = []
        self.observations: list[CollectionObservation] = []
        self.checks = 0
        self.deny_at: int | None = None
        self.dispatch_error: Exception | None = None
        self.observe_error: Exception | None = None
        self.wait_at: str | None = None
        self.entered = asyncio.Event()
        self.clock: Callable[[], float] = time.monotonic
        self.response = httpx.Response(
            200, content=BODY, headers={"content-type": "application/json"}
        )

    def check(self, request: GamalyticDetailRequest) -> None:
        assert request == self.request
        self.checks += 1
        self.events.append("check")
        if self.checks == self.deny_at:
            raise PermissionError("Synthetic current permission denied")

    async def dispatch(self, request: GamalyticDetailRequest) -> None:
        assert request == self.request
        self.events.append("dispatch")
        if self.dispatch_error:
            raise self.dispatch_error
        if self.wait_at == "dispatch":
            self.entered.set()
            await asyncio.Event().wait()

    async def observe(self, observation: CollectionObservation) -> None:
        self.events.append("observe")
        if self.observe_error:
            raise self.observe_error
        if self.wait_at == "observe":
            self.entered.set()
            await asyncio.Event().wait()
        self.observations.append(observation)

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.events.append("http")
        self.requests.append(request)
        return self.response

    def source(
        self,
        *,
        deadline: float | None = None,
        transport: httpx.MockTransport | None = None,
        key: SecretStr = KEY,
    ) -> GamalyticDetailSource:
        return GamalyticDetailSource(
            self.request,
            api_key=key,
            deadline=self.clock() + 60 if deadline is None else deadline,
            check=self.check,
            before_dispatch=self.dispatch,
            on_response=self.observe,
            synthetic=True,
            transport=transport or httpx.MockTransport(self.handle),
            utc_clock=lambda: NOW,
            clock=self.clock,
        )


def test_v2_country_field_is_one_bound_transport_request() -> None:
    request = GamalyticDetailRequest(
        version="gamalytic-detail-request-v2", subject_id="target", steam_app_id=12345
    )
    probe = Probe(request)
    probe.response = httpx.Response(
        200,
        content=BODY[:-1] + b', "countryData":{"us":20,"cn":0,"gb":"invalid"}}',
        headers={"content-type": "application/json"},
    )
    source = probe.source()
    saved = asyncio.run(source.acquire())
    assert saved.countries and saved.countries.state == "partial"
    assert saved.countries.rows[1].percentage == 0
    assert len(saved.estimates) == 2
    assert len(probe.requests) == len(probe.observations) == 1
    assert dict(probe.requests[0].url.params) == {
        "fields": REQUEST.fields + ",countryData"
    }
    with pytest.raises(ValueError, match="cannot be replayed"):
        asyncio.run(source.acquire())
    assert len(probe.requests) == 1


def test_fixed_request_safe_observation_and_single_use(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The original v1 wire remains the default for the existing fixture.
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:1")
    probe = Probe()
    source = probe.source()
    result = asyncio.run(source.acquire())
    assert result.request == REQUEST and result.retrieved_at == NOW
    assert {row.field: row.value for row in result.estimates} == {
        "copiesSold": Decimal(12),
        "owners": Decimal(20),
    }
    assert len(probe.requests) == 1
    wire = probe.requests[0]
    assert wire.method == "GET"
    assert str(wire.url).split("?")[0] == GAMALYTIC_DETAIL_ENDPOINT + "12345"
    assert dict(wire.url.params) == {"fields": REQUEST.fields}
    assert wire.headers["api-key"] == KEY.get_secret_value()
    assert wire.headers["accept-encoding"] == "identity"
    assert "cookie" not in wire.headers and "authorization" not in wire.headers
    assert not wire.content and KEY.get_secret_value() not in str(wire.url)
    assert 0 < wire.extensions["timeout"]["read"] <= 10
    observed = probe.observations[0]
    assert observed.status_code == 200 and observed.body_complete
    assert observed.received_bytes == len(BODY)
    assert KEY.get_secret_value() not in result.model_dump_json()
    assert KEY.get_secret_value() not in observed.model_dump_json()
    assert probe.events.index("dispatch") < probe.events.index("http")
    assert probe.events.index("http") < probe.events.index("observe")
    with pytest.raises(ValueError, match="cannot be replayed"):
        asyncio.run(source.acquire())
    assert len(probe.requests) == 1


@pytest.mark.parametrize("deny_at", [1, 2, 3, 4, 5, 6])
def test_revocation_before_dispatch_during_receive_and_before_release(
    deny_at: int,
) -> None:
    probe = Probe()
    probe.deny_at = deny_at
    with pytest.raises(PermissionError):
        asyncio.run(probe.source().acquire())
    assert len(probe.requests) == (0 if deny_at <= 2 else 1)
    if deny_at >= 3:
        observed = probe.observations[0]
        assert observed.body_complete == (deny_at >= 5)
        assert observed.received_bytes == (0 if deny_at == 3 else len(BODY))


@pytest.mark.parametrize("stage", ["dispatch", "observe"])
@pytest.mark.parametrize("error_type", [RuntimeError, TimeoutError, httpx.ReadTimeout])
def test_unacknowledged_journal_is_never_an_ordinary_source_omission(
    stage: str, error_type: type[Exception]
) -> None:
    probe = Probe()
    error = error_type("Synthetic journal failure")
    if stage == "dispatch":
        probe.dispatch_error = error
    else:
        probe.observe_error = error
    source = probe.source()
    with pytest.raises(error_type) as failure:
        asyncio.run(source.acquire())
    assert failure.value is error
    assert len(probe.requests) == (1 if stage == "observe" else 0)
    assert not probe.observations
    with pytest.raises(ValueError, match="cannot be replayed"):
        asyncio.run(source.acquire())


@pytest.mark.parametrize("stage", ["dispatch", "observe"])
def test_journal_wait_has_the_original_execution_deadline(stage: str) -> None:
    probe = Probe()
    probe.wait_at = stage
    source = probe.source(deadline=time.monotonic() + 0.05)
    with pytest.raises(TimeoutError):
        asyncio.run(source.acquire())
    assert probe.entered.is_set()
    assert len(probe.requests) == (1 if stage == "observe" else 0)
    assert not probe.observations


@pytest.mark.parametrize("stage", ["dispatch", "observe"])
def test_journal_cancellation_remains_uncertain_without_redispatch(stage: str) -> None:
    async def scenario() -> None:
        probe = Probe()
        probe.wait_at = stage
        source = probe.source()
        task = asyncio.create_task(source.acquire())
        await asyncio.wait_for(probe.entered.wait(), 1)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert not probe.observations
        assert len(probe.requests) == (1 if stage == "observe" else 0)
        with pytest.raises(ValueError, match="cannot be replayed"):
            await source.acquire()

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "status, code",
    [
        (302, "gamalytic_response_invalid"),
        (400, "gamalytic_request_rejected"),
        (401, "gamalytic_permission"),
        (403, "gamalytic_permission"),
        (404, "gamalytic_unavailable"),
        (429, "gamalytic_rate_limited"),
        (503, "gamalytic_upstream"),
    ],
)
def test_http_failure_does_not_retry_redirect_or_retain_diagnostic(
    status: int, code: str
) -> None:
    probe = Probe()
    probe.response = httpx.Response(
        status,
        content=b"private provider error",
        headers={"location": "https://other.invalid/credential-receiver"},
    )
    with pytest.raises(GamalyticDetailSourceError) as failure:
        asyncio.run(probe.source().acquire())
    assert str(failure.value) == code
    assert len(probe.requests) == 1
    assert not isinstance(failure.value, GamalyticDetailTransportError)
    observed = probe.observations[0]
    assert observed.status_code == status
    assert not observed.body_complete and observed.received_bytes == 0
    assert "private" not in observed.model_dump_json()


@pytest.mark.parametrize(
    "case",
    ["type", "encoding", "length-invalid", "length-too-large", "json", "identity"],
)
def test_response_metadata_and_projection_failures(case: str) -> None:
    probe = Probe()
    headers = {"content-type": "application/json"}
    content = BODY
    if case == "type":
        headers["content-type"] = "text/html"
    elif case == "encoding":
        headers["content-encoding"] = "unsupported"
    elif case == "length-invalid":
        headers["content-length"] = "-1"
    elif case == "length-too-large":
        headers["content-length"] = str(GAMALYTIC_DETAIL_BYTES + 1)
    elif case == "json":
        content = b"not a valid response"
    else:
        content = BODY.replace(b"12345", b"12346")
    probe.response = httpx.Response(200, headers=headers, content=content)
    with pytest.raises(GamalyticDetailSourceError, match="gamalytic_response_invalid"):
        asyncio.run(probe.source().acquire())
    observed = probe.observations[0]
    complete = case in {"json", "identity"}
    assert observed.body_complete == complete
    assert observed.received_bytes == (len(content) if complete else 0)


class BodyStream(httpx.AsyncByteStream):
    def __init__(self, mode: str) -> None:
        self.mode = mode
        self.closed = False
        self.entered = asyncio.Event()

    async def __aiter__(self) -> AsyncIterator[bytes]:
        yield b"x" * 8192
        self.entered.set()
        if self.mode == "oversized":
            for _ in range(GAMALYTIC_DETAIL_BYTES // 8192):
                yield b"x" * 8192
        elif self.mode == "broken":
            raise httpx.ReadError("Synthetic private transport error")
        elif self.mode == "timeout":
            raise httpx.ReadTimeout("Synthetic private transport timeout")
        else:
            await asyncio.Event().wait()

    async def aclose(self) -> None:
        self.closed = True


@pytest.mark.parametrize(
    "mode, code, received",
    [
        ("oversized", "gamalytic_response_invalid", GAMALYTIC_DETAIL_BYTES + 8192),
        ("broken", "gamalytic_response_invalid", 8192),
        ("timeout", "gamalytic_timeout", 8192),
    ],
)
def test_stream_limits_and_failures_preserve_headers_and_close(
    mode: str, code: str, received: int
) -> None:
    probe = Probe()
    stream = BodyStream(mode)
    probe.response = httpx.Response(
        200, stream=stream, headers={"content-type": "application/json"}
    )
    with pytest.raises(GamalyticDetailSourceError) as failure:
        asyncio.run(probe.source().acquire())
    assert failure.value.code == code
    assert not isinstance(failure.value, GamalyticDetailTransportError)
    assert stream.closed and len(probe.requests) == 1
    observed = probe.observations[0]
    assert observed.status_code == 200 and not observed.body_complete
    assert observed.received_bytes == received


@pytest.mark.parametrize("error_type", [httpx.ConnectError, httpx.ReadTimeout])
def test_no_headers_is_not_a_zero_cost_receipt(
    error_type: type[httpx.HTTPError],
) -> None:
    probe = Probe()

    def fail(request: httpx.Request) -> httpx.Response:
        probe.requests.append(request)
        raise error_type("private diagnostic")

    with pytest.raises(GamalyticDetailTransportError) as failure:
        asyncio.run(probe.source(transport=httpx.MockTransport(fail)).acquire())
    assert failure.value.reason in {"gamalytic_upstream", "gamalytic_timeout"}
    assert "private" not in str(failure.value)
    assert len(probe.requests) == 1 and not probe.observations


@pytest.mark.parametrize("headers_received", [False, True])
def test_provider_deadline_is_ordinary_but_keeps_any_received_observation(
    headers_received: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "game_market_intel.sources.gamalytic_detail_source.GAMALYTIC_DETAIL_SECONDS",
        0.02,
    )
    probe = Probe()
    stream = BodyStream("wait")
    if headers_received:
        probe.response = httpx.Response(
            200, stream=stream, headers={"content-type": "application/json"}
        )

    async def handle(request: httpx.Request) -> httpx.Response:
        if headers_received:
            return probe.handle(request)
        probe.requests.append(request)
        await asyncio.Event().wait()
        raise AssertionError("Unreachable")

    with pytest.raises(GamalyticDetailSourceError, match="gamalytic_timeout") as error:
        asyncio.run(probe.source(transport=httpx.MockTransport(handle)).acquire())
    assert isinstance(error.value, GamalyticDetailTransportError) != headers_received
    assert len(probe.requests) == 1
    if headers_received:
        assert stream.closed and not probe.observations[0].body_complete
        assert probe.observations[0].received_bytes == 8192
    else:
        assert not probe.observations


def test_cancelled_body_is_not_a_completed_source_failure() -> None:
    async def scenario() -> None:
        probe = Probe()
        stream = BodyStream("wait")
        probe.response = httpx.Response(
            200, stream=stream, headers={"content-type": "application/json"}
        )
        source = probe.source()
        task = asyncio.create_task(source.acquire())
        await asyncio.wait_for(stream.entered.wait(), 1)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert stream.closed and not probe.observations[0].body_complete
        assert probe.observations[0].received_bytes == 8192
        with pytest.raises(ValueError, match="cannot be replayed"):
            await source.acquire()
        assert len(probe.requests) == 1

    asyncio.run(scenario())


def test_concurrent_entry_produces_one_dispatch() -> None:
    async def scenario() -> None:
        probe = Probe()
        source = probe.source()
        results = await asyncio.gather(
            source.acquire(), source.acquire(), return_exceptions=True
        )
        assert sum(isinstance(row, GamalyticDetailSnapshot) for row in results) == 1
        assert sum(isinstance(row, ValueError) for row in results) == 1
        assert probe.events.count("dispatch") == 1
        assert len(probe.requests) == len(probe.observations) == 1

    asyncio.run(scenario())


@pytest.mark.parametrize("deadline", [float("inf"), float("-inf"), float("nan")])
def test_nonfinite_deadline_is_not_an_unbounded_execution(deadline: float) -> None:
    probe = Probe()
    with pytest.raises(ValueError, match="finite bound"):
        probe.source(deadline=deadline)
    assert not probe.events


def test_expired_execution_never_dispatches() -> None:
    probe = Probe()
    with pytest.raises(TimeoutError, match="execution deadline expired"):
        asyncio.run(probe.source(deadline=time.monotonic() - 1).acquire())
    assert probe.events == ["check"]


@pytest.mark.parametrize(
    "key",
    ["", "synthetic\r\nCookie: value", "非密钥", "x" * 4097],
    ids=["empty", "injection", "non-ascii", "too-long"],
)
def test_credential_validation_has_no_secret_diagnostic(key: str) -> None:
    probe = Probe()
    with pytest.raises(ValueError) as failure:
        probe.source(key=SecretStr(key))
    assert str(failure.value) == "Invalid Gamalytic credential format."
    assert not probe.events


@pytest.mark.parametrize("headers_received", [False, True])
def test_execution_expiry_during_http_is_not_a_provider_omission(
    headers_received: bool,
) -> None:
    async def scenario() -> None:
        probe = Probe()
        stream = BodyStream("wait")
        if headers_received:
            probe.response = httpx.Response(
                200, stream=stream, headers={"content-type": "application/json"}
            )

        async def handle(request: httpx.Request) -> httpx.Response:
            if headers_received:
                return probe.handle(request)
            probe.requests.append(request)
            await asyncio.Event().wait()
            raise AssertionError("Unreachable")

        source = probe.source(
            deadline=time.monotonic() + 0.05,
            transport=httpx.MockTransport(handle),
        )
        with pytest.raises(TimeoutError, match="execution deadline expired"):
            await source.acquire()
        assert len(probe.requests) == 1 and not probe.observations
        if headers_received:
            assert stream.closed

    asyncio.run(scenario())


def test_observed_response_cannot_be_released_after_original_deadline() -> None:
    tick = [0.0]

    class LateObservation(Probe):
        async def observe(self, observation: CollectionObservation) -> None:
            await super().observe(observation)
            tick[0] = 60.0

    probe = LateObservation()
    probe.clock = lambda: tick[0]
    with pytest.raises(TimeoutError, match="execution deadline expired"):
        asyncio.run(probe.source(deadline=60).acquire())
    assert len(probe.requests) == 1 and probe.observations[0].body_complete


def test_partial_body_timeout_cannot_hide_a_later_unconfirmed_observation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "game_market_intel.sources.gamalytic_detail_source.GAMALYTIC_DETAIL_SECONDS",
        0.01,
    )
    probe = Probe()
    stream = BodyStream("wait")
    probe.wait_at = "observe"
    probe.response = httpx.Response(
        200, stream=stream, headers={"content-type": "application/json"}
    )
    with pytest.raises(TimeoutError):
        asyncio.run(probe.source(deadline=time.monotonic() + 0.05).acquire())
    assert stream.closed and probe.entered.is_set()
    assert len(probe.requests) == 1 and not probe.observations


@pytest.mark.parametrize("check_number", [3, 4])
def test_authority_dependency_failure_is_not_a_supplier_failure(
    check_number: int,
) -> None:
    class UnavailableAuthority(Probe):
        def check(self, request: GamalyticDetailRequest) -> None:
            super().check(request)
            if self.checks == check_number:
                raise httpx.ReadTimeout("Private authority dependency detail")

    probe = UnavailableAuthority()
    with pytest.raises(RuntimeError) as failure:
        asyncio.run(probe.source().acquire())
    assert str(failure.value) == "Current Gamalytic authority could not be confirmed."
    assert len(probe.requests) == 1
    assert not probe.observations[0].body_complete


def test_synthetic_cannot_construct_an_ambient_transport() -> None:
    probe = Probe()
    with pytest.raises(ValueError, match="explicit mock"):
        GamalyticDetailSource(
            REQUEST,
            api_key=KEY,
            deadline=time.monotonic() + 60,
            check=probe.check,
            before_dispatch=probe.dispatch,
            on_response=probe.observe,
            synthetic=True,
        )
    assert not probe.events
