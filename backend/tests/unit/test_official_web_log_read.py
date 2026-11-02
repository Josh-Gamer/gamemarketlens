"""Mock HTTP only: bounded accounting reads never recollect or settle a page."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator, Callable
from datetime import timedelta
from typing import TYPE_CHECKING

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.research_reports.official_web_reconciliation import (
    WEB_LOG_BYTES,
    WebLogUnavailable,
)
from game_market_intel.services.official_web_log_read import OfficialWebLogRead
from game_market_intel.storage.postgresql.automatic_collection import canonical

if TYPE_CHECKING:
    from test_official_web_projection import NOW
    from test_official_web_reconciliation import journal, logs
else:
    from tests.unit.test_official_web_projection import NOW
    from tests.unit.test_official_web_reconciliation import journal, logs


class Probe:
    def __init__(self) -> None:
        self.saved = journal()
        self.sent: list[httpx.Request] = []
        self.now = 0.0
        self.key_reads = 0
        self.checks = 0
        self.authorize: Callable[[], None] = lambda: None
        self.answer: Callable[[httpx.Request], httpx.Response] = lambda _: (
            httpx.Response(
                200, content=logs(), headers={"content-type": "application/json"}
            )
        )

    def check(self) -> None:
        self.checks += 1
        self.authorize()

    def key(self) -> SecretStr:
        self.key_reads += 1
        return SecretStr("synthetic-private-key")

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.sent.append(request)
        return self.answer(request)

    def reader(self, *, deadline: float = 20) -> OfficialWebLogRead:
        return OfficialWebLogRead(
            self.saved,
            authenticated_account_sha256="4" * 64,
            api_key=self.key,
            check=self.check,
            deadline=deadline,
            transport=httpx.MockTransport(self.handle),
            clock=lambda: self.now,
            utc_clock=lambda: NOW + timedelta(days=2),
        )


def test_exact_key_scoped_request_and_safe_result_after_original_expiry() -> None:
    probe = Probe()
    original = canonical(probe.saved)
    reader = probe.reader()
    result = asyncio.run(reader.read())
    assert len(probe.sent) == probe.key_reads == 1
    sent = probe.sent[0]
    assert sent.method == "POST" and str(sent.url) == "https://api.tavily.com/logs"
    assert sent.headers["authorization"] == "Bearer synthetic-private-key"
    assert sent.headers["accept-encoding"] == "identity"
    assert json.loads(sent.content) == {
        "limit": 100,
        "start_date": NOW.date().isoformat(),
        "end_date": (NOW + timedelta(days=1)).date().isoformat(),
        "endpoints": ["search"],
        "filter_by_api_key": True,
    }
    assert result.evidence.binding_sha256 == probe.saved.binding.sha256
    assert canonical(probe.saved) == original
    assert probe.saved.money is None and probe.saved.credits is None
    assert "private" not in result.receipt.model_dump_json()
    with pytest.raises(WebLogUnavailable):
        asyncio.run(reader.read())
    assert len(probe.sent) == probe.key_reads == 1


@pytest.mark.parametrize("status", [301, 302, 307, 400, 401, 403, 429, 500, 504])
def test_no_redirect_retry_or_zero_on_http_failure(status: int) -> None:
    probe = Probe()
    probe.answer = lambda _: httpx.Response(
        status,
        content=b"PRIVATE RESPONSE",
        headers={"location": "https://untrusted.invalid/"},
    )
    reader = probe.reader()
    with pytest.raises(WebLogUnavailable) as error:
        asyncio.run(reader.read())
    assert "PRIVATE" not in str(error.value)
    with pytest.raises(WebLogUnavailable):
        asyncio.run(reader.read())
    assert len(probe.sent) == 1 and probe.saved.held_credits == 1


@pytest.mark.parametrize(
    "headers",
    [
        {"content-type": "text/html"},
        {"content-encoding": "gzip"},
        {"content-length": "-1"},
        {"content-length": str(WEB_LOG_BYTES + 1)},
        {"content-length": "9999999999999999999999"},
        {"content-length": "1"},
    ],
)
def test_invalid_headers_or_length_never_return_evidence(
    headers: dict[str, str],
) -> None:
    probe = Probe()
    probe.answer = lambda _: httpx.Response(
        200, content=logs(), headers={"content-type": "application/json", **headers}
    )
    with pytest.raises(WebLogUnavailable):
        asyncio.run(probe.reader().read())
    assert len(probe.sent) == 1 and probe.saved.credits is None


class Chunks(httpx.AsyncByteStream):
    def __init__(self, values: list[bytes]) -> None:
        self.values = values
        self.closed = False
        self.reads = 0

    async def __aiter__(self) -> AsyncIterator[bytes]:
        for value in self.values:
            self.reads += 1
            yield value

    async def aclose(self) -> None:
        self.closed = True


def test_stream_bound_stops_before_later_chunks_and_closes() -> None:
    probe = Probe()
    stream = Chunks([b"x" * 8192] * 18)
    probe.answer = lambda _: httpx.Response(
        200, stream=stream, headers={"content-type": "application/json"}
    )
    with pytest.raises(WebLogUnavailable):
        asyncio.run(probe.reader().read())
    assert stream.reads == 17 and stream.closed
    assert probe.saved.held_credits == 1


@pytest.mark.parametrize("failure", [httpx.ConnectError, httpx.ReadTimeout])
def test_transport_failure_is_sanitized_without_replay(
    failure: type[httpx.HTTPError],
) -> None:
    probe = Probe()

    def fail(_request: httpx.Request) -> httpx.Response:
        raise failure("synthetic-private-key")

    probe.answer = fail
    reader = probe.reader()
    with pytest.raises(WebLogUnavailable) as error:
        asyncio.run(reader.read())
    assert "private-key" not in str(error.value)
    with pytest.raises(WebLogUnavailable):
        asyncio.run(reader.read())
    assert len(probe.sent) == 1


def test_account_and_synthetic_transport_refuse_before_credential_access() -> None:
    probe = Probe()
    for account, transport in [
        ("a" * 64, httpx.MockTransport(probe.handle)),
        ("4" * 64, None),
    ]:
        with pytest.raises(WebLogUnavailable):
            OfficialWebLogRead(
                probe.saved,
                authenticated_account_sha256=account,
                api_key=probe.key,
                check=probe.check,
                deadline=10,
                transport=transport,
            )
    assert probe.key_reads == 0 and not probe.sent


@pytest.mark.parametrize("deadline", [0, -1, float("nan"), float("inf")])
def test_invalid_or_expired_lookup_has_no_dispatch(deadline: float) -> None:
    probe = Probe()
    with pytest.raises(WebLogUnavailable):
        asyncio.run(probe.reader(deadline=deadline).read())
    assert not probe.sent and probe.key_reads == 0


@pytest.mark.parametrize("when", ["before", "response"])
def test_authority_revocation_is_not_an_ordinary_source_failure(when: str) -> None:
    probe = Probe()

    def revoked() -> None:
        raise PermissionError("synthetic revoked authority")

    if when == "before":
        probe.authorize = revoked
    else:

        def answer(_request: httpx.Request) -> httpx.Response:
            probe.authorize = revoked
            return httpx.Response(200, json={})

        probe.answer = answer
    with pytest.raises(PermissionError):
        asyncio.run(probe.reader().read())
    assert len(probe.sent) == (0 if when == "before" else 1)
    assert probe.saved.credits is None


def test_guard_timeout_is_not_mistaken_for_network_deadline() -> None:
    probe = Probe()

    def answer(_request: httpx.Request) -> httpx.Response:
        def expired_guard() -> None:
            raise TimeoutError("synthetic authority check")

        probe.authorize = expired_guard
        return httpx.Response(200, json={})

    probe.answer = answer
    with pytest.raises(TimeoutError, match="authority check"):
        asyncio.run(probe.reader().read())


def test_total_monotonic_budget_does_not_reset_at_headers() -> None:
    probe = Probe()

    def late(_request: httpx.Request) -> httpx.Response:
        probe.now = 10.1
        return httpx.Response(
            200, content=logs(), headers={"content-type": "application/json"}
        )

    probe.answer = late
    with pytest.raises(WebLogUnavailable):
        asyncio.run(probe.reader(deadline=20).read())
    assert len(probe.sent) == 1 and probe.saved.money is None


@pytest.mark.parametrize("cancelled", [False, True])
def test_timeout_or_cancellation_never_retries_or_mutates_accounting(
    cancelled: bool,
) -> None:
    async def scenario() -> None:
        probe = Probe()
        started = asyncio.Event()

        async def pending(request: httpx.Request) -> httpx.Response:
            probe.sent.append(request)
            started.set()
            await asyncio.Event().wait()
            raise AssertionError("Never resolves")

        reader = OfficialWebLogRead(
            probe.saved,
            authenticated_account_sha256="4" * 64,
            api_key=probe.key,
            check=probe.check,
            deadline=10 if cancelled else 0.02,
            transport=httpx.MockTransport(pending),
            clock=lambda: 0,
            utc_clock=lambda: NOW + timedelta(seconds=3),
        )
        task = asyncio.create_task(reader.read())
        await started.wait()
        if cancelled:
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
        else:
            with pytest.raises(WebLogUnavailable):
                await task
        with pytest.raises(WebLogUnavailable):
            await reader.read()
        assert len(probe.sent) == 1
        assert probe.saved.money is None and probe.saved.held_credits == 1

    asyncio.run(scenario())
