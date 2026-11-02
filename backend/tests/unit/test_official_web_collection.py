"""Mock HTTP, real record transitions and local/shared scheduler boundaries."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import timedelta
from decimal import Decimal
from typing import TYPE_CHECKING

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.official_web_accounting import (
    OfficialWebCollectionRecord,
    WebReleaseReason,
)
from game_market_intel.research_reports.official_web_binding import (
    OfficialWebCollectionBinding,
)
from game_market_intel.services.official_web_collection import collect_official_web
from game_market_intel.source_scheduling import SourceTurnExpired, SourceWaitRejected
from game_market_intel.sources.official_web_source import (
    OfficialWebExecutionExpired,
    OfficialWebSourceError,
    WebFailure,
    WebObservation,
    WebSnapshot,
)

if TYPE_CHECKING:
    from test_official_web_binding import binding
    from test_official_web_projection import NOW, discovery
else:
    from tests.unit.test_official_web_binding import binding
    from tests.unit.test_official_web_projection import NOW, discovery


class Probe:
    """Synthetic commit acknowledgements; not a SQL fee/admission implementation."""

    def __init__(self, value: OfficialWebCollectionBinding | None = None) -> None:
        self.binding = value or binding()
        self.journal = OfficialWebCollectionRecord(
            binding=self.binding, revision=1, state="reserved", updated_at=NOW
        )
        self.events: list[str] = []
        self.seconds = 0.0
        self.error_at: str | None = None
        self.error: Exception = RuntimeError("Synthetic lost acknowledgement")
        self.hold_at: str | None = None
        self.entered = asyncio.Event()
        self.queue_error: SourceWaitRejected | None = None
        self.exit_error: Exception | None = None
        self.revoked = False
        self.revoke_after_queue = False
        self.http_error: httpx.HTTPError | None = None
        self.status = 200
        self.body: object = {
            "query": self.binding.request.parameters.get("query"),
            "results": [],
            "usage": {"credits": 0},
        }
        self.skip_dispatch = False

    def require_current(self) -> None:
        if self.revoked:
            raise PermissionError("Synthetic permission revoked")

    async def ack(self, name: str) -> None:
        self.events.append(name)
        if self.error_at == name:
            raise self.error
        if self.hold_at == name:
            self.entered.set()
            await asyncio.Event().wait()

    async def dispatch(self) -> None:
        await self.ack("dispatch")
        if not self.skip_dispatch:
            self.journal = self.journal.dispatch(NOW + timedelta(seconds=self.seconds))

    async def observe(self, observation: WebObservation) -> None:
        await self.ack("observe")
        self.journal = self.journal.observe(
            observation, NOW + timedelta(seconds=self.seconds)
        )

    async def project(self, snapshot: WebSnapshot) -> None:
        await self.ack("project")
        assert "leave" in self.events
        self.journal = self.journal.project(
            snapshot, NOW + timedelta(seconds=self.seconds)
        )

    async def fail(self, reason: WebFailure) -> None:
        await self.ack("fail")
        self.journal = self.journal.fail(reason, NOW + timedelta(seconds=self.seconds))

    async def release(self, reason: WebReleaseReason) -> None:
        await self.ack("release")
        self.journal = self.journal.release(
            reason, NOW + timedelta(seconds=self.seconds)
        )

    @asynccontextmanager
    async def turn(self, value: OfficialWebCollectionBinding) -> AsyncIterator[None]:
        assert value == self.binding
        self.events.append("queue")
        if self.queue_error:
            raise self.queue_error
        self.revoked = self.revoke_after_queue
        try:
            yield
        finally:
            self.events.append("leave")
            if self.exit_error:
                raise self.exit_error

    def require_dispatch(self, value: OfficialWebCollectionBinding) -> None:
        assert value == self.binding
        assert "queue" in self.events and "leave" not in self.events

    def key(self) -> SecretStr:
        self.events.append("key")
        return SecretStr("synthetic-not-a-provider-key")

    async def handle(self, request: httpx.Request) -> httpx.Response:
        await self.ack("http")
        assert self.journal.state == "dispatched"
        if self.http_error:
            raise self.http_error
        return httpx.Response(self.status, json=self.body)

    async def collect(self) -> WebSnapshot | None:
        return await collect_official_web(
            self,
            turns=self,
            api_key=self.key,
            transport=httpx.MockTransport(self.handle),
            utc_clock=lambda: NOW + timedelta(seconds=self.seconds),
            monotonic=lambda: self.seconds,
        )


def test_saved_search_and_zero_reported_usage_do_not_settle_either_ledger() -> None:
    probe = Probe()
    result = asyncio.run(probe.collect())
    assert probe.events == [
        "queue",
        "key",
        "dispatch",
        "http",
        "observe",
        "leave",
        "project",
    ]
    assert probe.journal.snapshot == result
    assert probe.journal.state == "finished"
    assert probe.journal.actual_usd_nano is None
    assert probe.journal.held_usd_nano == 100
    assert probe.journal.held_credits == Decimal(1)
    with pytest.raises(ResearchCostUnavailable):
        asyncio.run(probe.collect())
    assert probe.events.count("http") == 1


def test_extract_keeps_successful_page_and_failed_page_without_retry() -> None:
    request = discovery().extraction((0, 1))
    probe = Probe(binding(request))
    probe.body = {
        "results": [{"url": request.pages[0].url, "raw_content": "Saved useful text."}],
        "failed_results": [{"url": request.pages[1].url, "error": "Unavailable"}],
        "usage": {"credits": 0},
    }
    result = asyncio.run(probe.collect())
    assert result is not None
    assert "Saved useful text." in result.model_dump_json()
    assert probe.journal.snapshot == result
    assert probe.events.count("http") == 1
    assert probe.journal.held_usd_nano == 100


@pytest.mark.parametrize(
    ("status", "reason"),
    [
        (429, "web_rate_limited"),
        (432, "web_allowance"),
        (503, "web_upstream"),
        (404, "web_response_invalid"),
    ],
)
def test_ordinary_failure_preserves_other_completed_sources(
    status: int, reason: str
) -> None:
    async def run() -> None:
        first, failed, last = Probe(), Probe(), Probe()
        earlier = await first.collect()
        failed.status = status
        assert await failed.collect() is None
        later = await last.collect()
        assert first.journal.snapshot == earlier and last.journal.snapshot == later
        assert failed.journal.failure == reason
        assert failed.journal.actual_usd_nano is None
        assert failed.journal.held_usd_nano == 100
        assert failed.events.count("http") == 1

    asyncio.run(run())


@pytest.mark.parametrize("status", [400, 401, 403, 422])
def test_permission_and_invalid_request_stop_with_original_observation(
    status: int,
) -> None:
    probe = Probe()
    probe.status = status
    with pytest.raises(OfficialWebSourceError):
        asyncio.run(probe.collect())
    assert probe.journal.observation is not None
    assert probe.journal.observation.status_code == status
    assert probe.journal.state == "finished"
    assert probe.journal.held_usd_nano == 100
    assert "project" not in probe.events


@pytest.mark.parametrize(
    "error",
    [httpx.ReadTimeout("synthetic"), httpx.ConnectError("synthetic")],
    ids=["timeout", "connection"],
)
def test_no_response_is_ordinary_source_gap_but_unknown_fee(
    error: httpx.HTTPError,
) -> None:
    probe = Probe()
    probe.http_error = error
    assert asyncio.run(probe.collect()) is None
    assert probe.journal.state == "finished"
    assert probe.journal.observation is None
    assert probe.journal.actual_usd_nano is None
    assert probe.journal.held_credits == Decimal(1)


@pytest.mark.parametrize(
    "action", ["dispatch", "observe", "project", "fail", "release"]
)
def test_acknowledgement_failure_never_returns_a_success_or_false_gap(
    action: str,
) -> None:
    probe = Probe()
    probe.error_at = action
    if action == "fail":
        probe.status = 503
    if action == "release":
        probe.queue_error = SourceWaitRejected("source_queue_full")
    with pytest.raises(RuntimeError, match="lost acknowledgement"):
        asyncio.run(probe.collect())
    assert probe.events.count(action) == 1
    assert probe.journal.state not in {"finished", "released"}
    assert "http" not in probe.events if action in {"dispatch", "release"} else True


@pytest.mark.parametrize(
    "error",
    [
        OfficialWebSourceError("web_upstream"),
        SourceWaitRejected("source_queue_full"),
        SourceTurnExpired(),
    ],
    ids=["supplier-like", "queue-like", "turn-like"],
)
def test_ack_error_cannot_impersonate_source_failure(error: Exception) -> None:
    probe = Probe()
    probe.error_at, probe.error = "dispatch", error
    with pytest.raises(ResearchCostUncertain):
        asyncio.run(probe.collect())
    assert "http" not in probe.events and "release" not in probe.events


def test_unacknowledged_dispatch_state_never_reaches_http() -> None:
    probe = Probe()
    probe.skip_dispatch = True
    with pytest.raises(ResearchCostUncertain):
        asyncio.run(probe.collect())
    assert "http" not in probe.events


@pytest.mark.parametrize("reason", ["source_queue_full", "source_wait_expired"])
def test_queue_omission_does_not_access_key_or_consume_fee(reason: str) -> None:
    probe = Probe()
    probe.queue_error = SourceWaitRejected(
        "source_queue_full" if reason == "source_queue_full" else "source_wait_expired"
    )
    assert asyncio.run(probe.collect()) is None
    assert probe.events == ["queue", "release"]
    assert probe.journal.actual_usd_nano == 0
    assert probe.journal.held_credits == 0


@pytest.mark.parametrize("action", ["dispatch", "http", "observe", "project"])
def test_cancelled_lifecycle_never_refunds_or_repeats(action: str) -> None:
    async def run() -> None:
        probe = Probe()
        probe.hold_at = action
        task = asyncio.create_task(probe.collect())
        await asyncio.wait_for(probe.entered.wait(), 1)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert probe.events.count(action) == 1
        assert "release" not in probe.events and "fail" not in probe.events
        assert probe.journal.held_usd_nano == 100
        assert probe.journal.snapshot is None

    asyncio.run(run())


def test_revoked_after_wait_does_not_even_read_key() -> None:
    probe = Probe()
    probe.revoke_after_queue = True
    with pytest.raises(PermissionError):
        asyncio.run(probe.collect())
    assert probe.events == ["queue", "leave", "release"]
    assert probe.journal.state == "released"
    assert probe.journal.dispatched_at is None


@pytest.mark.parametrize(
    "error",
    [SourceWaitRejected("source_queue_full"), SourceTurnExpired()],
    ids=["cleanup-rejection", "cleanup-timeout"],
)
def test_cleanup_failure_does_not_publish_or_release_sent_work(
    error: Exception,
) -> None:
    probe = Probe()
    probe.exit_error = error
    if isinstance(error, SourceTurnExpired):
        assert asyncio.run(probe.collect()) is None
        assert probe.journal.failure == "web_timeout"
    else:
        with pytest.raises(SourceWaitRejected):
            asyncio.run(probe.collect())
        assert probe.journal.state == "returned"
    assert "project" not in probe.events and "release" not in probe.events
    assert probe.journal.held_usd_nano == 100


@pytest.mark.parametrize("action", ["dispatch", "http"])
def test_original_timer_never_retries_an_interrupted_ack_or_call(action: str) -> None:
    async def run() -> None:
        value = binding().model_copy(
            update={"deadline_at": NOW + timedelta(milliseconds=50)}
        )
        probe = Probe(value)
        probe.hold_at = action
        expected = (
            ResearchCostUncertain
            if action == "dispatch"
            else OfficialWebExecutionExpired
        )
        with pytest.raises(expected):
            await probe.collect()
        assert probe.events.count(action) == 1
        assert "release" not in probe.events and "project" not in probe.events
        assert probe.journal.held_usd_nano == 100

    asyncio.run(run())


def test_expiry_after_headers_keeps_late_observation_without_publication() -> None:
    class ExpiringProbe(Probe):
        async def handle(self, request: httpx.Request) -> httpx.Response:
            result = await super().handle(request)
            self.seconds = 60
            return result

    probe = ExpiringProbe()
    with pytest.raises(OfficialWebExecutionExpired):
        asyncio.run(probe.collect())
    assert probe.journal.state == "returned"
    assert probe.journal.observation is not None
    assert probe.journal.observation.status_code == 200
    assert not probe.journal.observation.body_complete
    assert probe.journal.snapshot is None
    assert probe.journal.held_usd_nano == 100
    assert probe.events.count("observe") == 1


def test_original_execution_expiry_is_not_ordinary_queue_omission() -> None:
    probe = Probe()
    probe.seconds = 60
    with pytest.raises(OfficialWebExecutionExpired):
        asyncio.run(probe.collect())
    assert probe.events == ["release"]
    assert probe.journal.state == "released"
    assert probe.journal.dispatched_at is None
