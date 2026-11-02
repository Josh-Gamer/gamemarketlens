"""Actual owned source adapters and HTTP parsers with synthetic UoW commits.

No provider traffic or SQL admission claim. Concurrency is coordinated by events,
not faster fake sleeps; a slow independent supplier must not serialize the other.
"""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid5

import httpx
import pytest

from game_market_intel.authentication.business_session import (
    SessionAuthorizationRequired,
)
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.research_reports.event_model_input import PreparedEventInput
from game_market_intel.research_reports.news_collection_completion import (
    NewsCollectionReceipt,
)
from game_market_intel.research_reports.news_collection_run import NewsCollectionRun
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.services.event_collection import collect_event_input
from game_market_intel.services.owned_official_web_phase import OwnedOfficialWebPhase
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.services.source_scheduler import SourceScheduler

if TYPE_CHECKING:
    from test_event_model_input import steam
    from test_news_collection import Probe as SteamProbe
    from test_owned_official_web import Probe as WebProbe
else:
    from tests.unit.test_event_model_input import steam
    from tests.unit.test_news_collection import Probe as SteamProbe
    from tests.unit.test_owned_official_web import Probe as WebProbe


class Probe:
    def __init__(self) -> None:
        self.web = WebProbe()
        self.steam = SteamProbe()
        done, _ = steam(self.web)
        binding = done.binding
        assert binding.plan is not None
        self.steam.saved = NewsCollectionRun(
            **{
                **done.model_dump(),
                "run_id": uuid5(
                    self.web.worker.product.attempt_id,
                    "news:" + self.web.execution.sha256,
                ),
                "state": "collecting",
                "revision": 1,
                "created_at": binding.created_at,
                "updated_at": binding.created_at,
                "closed_at": None,
                "collection_receipts": tuple(
                    NewsCollectionReceipt(
                        source_sha256=fingerprint(source.model_dump(mode="json")),
                        updated_at=binding.created_at,
                    )
                    for source in binding.plan.sources
                ),
            }
        )
        self.steam.context = self.web.worker.product
        self.steam.proof = self.web.worker.authorization
        self.steam.pending = self.steam.saved
        self.steam.now = self.web.now()
        prior_enter = self.steam.enter

        def enter() -> Any:
            self.steam.now = self.web.now()
            return prior_enter()

        self.steam.unit.__enter__.side_effect = enter
        self.steam.unit.news_projections.capture_known.side_effect = (
            self.read_projections
        )
        self.scheduler = SourceScheduler()
        self.gate = SourceAcquisitionGate(scheduler=self.scheduler)
        self.steam_started = asyncio.Event()
        self.web_started = asyncio.Event()
        self.steam_release = asyncio.Event()
        self.web_release = asyncio.Event()
        self.web_finished = asyncio.Event()
        self.steam_returned = asyncio.Event()
        self.cleanup_started = asyncio.Event()
        self.cleanup_release = asyncio.Event()
        self.block_steam = False
        self.block_web = False
        self.block_cleanup = False
        self.steam_status: int | str = 200
        self.phase = OwnedOfficialWebPhase(
            self.web.factory,
            self.web.executor,
            self.gate,
            api_key=self.web.key,
            transport=httpx.MockTransport(self.web_http),
            clock=self.web.now,
        )

    def read_projections(self, journal: NewsCollectionRun) -> tuple[Any, ...]:
        assert self.steam.active and journal == self.steam.saved
        assert journal.state == "known"
        return tuple(self.steam.projections.values())

    async def steam_http(self, request: httpx.Request) -> httpx.Response:
        assert not self.steam.active and not self.web.active
        assert self.steam.saved.collection_receipts[0].state == "dispatched"
        self.steam_started.set()
        try:
            await self.web_started.wait()
            if self.block_steam:
                await self.steam_release.wait()
            self.steam.requests.append(0)
            if self.steam_status == "timeout":
                raise httpx.ReadTimeout("Synthetic Steam timeout", request=request)
            source = self.steam.saved.binding.plan
            assert source is not None
            row = source.sources[0]
            items = (
                []
                if self.steam_status == "empty"
                else [
                    dict(
                        appid=row.request.steam_app_id,
                        gid="123",
                        title="Synthetic saved update",
                        url="https://example.test/news",
                        feedname=row.feed_names[0],
                        feedlabel="Synthetic",
                        date=int((self.web.started - timedelta(days=1)).timestamp()),
                        is_external_url=True,
                        contents="Independent retained Steam evidence.",
                    )
                ]
            )
            self.steam_returned.set()
            return httpx.Response(
                self.steam_status if isinstance(self.steam_status, int) else 200,
                json=dict(
                    appnews=dict(appid=row.request.steam_app_id, newsitems=items)
                ),
            )
        finally:
            if self.block_cleanup:
                self.cleanup_started.set()
                await self.cleanup_release.wait()

    async def web_http(self, request: httpx.Request) -> httpx.Response:
        assert not self.steam.active and not self.web.active
        self.web_started.set()
        await self.steam_started.wait()
        if self.block_web:
            await self.web_release.wait()
        response = await self.web.handle(request)
        if request.url.path.endswith("extract"):
            self.web_finished.set()
        return response

    async def run(self) -> PreparedEventInput:
        return await collect_event_input(
            self.web.captured,
            self.web.execution.policy,
            self.web.quote,
            self.web.checkpoint,
            self.steam.factory,
            self.web.executor,
            self.gate,
            self.phase,
            cancelled=lambda: self.web.cancelled,
            check=self.web.check,
            transport=httpx.MockTransport(self.steam_http),
            clock=self.web.now,
        )


def run(probe: Probe) -> PreparedEventInput:
    async def bounded() -> PreparedEventInput:
        async with asyncio.timeout(3):
            return await probe.run()

    with probe.web.scope():
        return asyncio.run(bounded())


@pytest.mark.parametrize("slow", ["steam", "web"])
def test_independent_sources_overlap_and_save_without_model_permit(slow: str) -> None:
    probe = Probe()
    probe.block_steam = slow == "steam"
    probe.block_web = slow == "web"
    before = probe.web.captured.attempt.model_dump_json()
    checkpoint = probe.web.checkpoint.model_dump_json()

    async def scenario() -> PreparedEventInput:
        async with asyncio.timeout(3):
            pending = asyncio.create_task(probe.run())
            if slow == "steam":
                await probe.web_finished.wait()
                await asyncio.sleep(0)
                assert all(
                    row.state == "finished" for row in probe.web.journals.values()
                )
                assert probe.steam.saved.state == "collecting"
                probe.steam_release.set()
            else:
                await probe.steam_returned.wait()
                await asyncio.sleep(0)
                assert probe.steam.saved.state == "known"
                assert next(iter(probe.web.journals.values())).state == "dispatched"
                probe.web_release.set()
            return await pending

    with probe.web.scope():
        result = asyncio.run(scenario())
    assert len(result.records) == 2
    assert {row.version for row in result.records} == {
        "retained-news-excerpt-v1",
        "retained-official-web-excerpt-v1",
    }
    assert before == probe.web.captured.attempt.model_dump_json()
    assert checkpoint == probe.web.checkpoint.model_dump_json()
    assert probe.web.checkpoint.current is not None
    assert result.scope.phase_started_at == probe.web.checkpoint.current.started_at
    assert result.scope.phase_deadline_at == probe.web.checkpoint.current.deadline_at
    assert probe.steam.requests == [0] and len(probe.web.calls) == 2
    assert all(stage.state == "planned" for stage in probe.web.attempt.stages[2:])
    assert all(row.money is None for row in result.web)
    with pytest.raises(ValueError, match="fee recovery"):
        result.model_binding(UUID(int=500), now=probe.web.now())


@pytest.mark.parametrize("status", [503, "timeout", "empty"])
def test_failed_steam_keeps_the_other_valid_webpage(status: int | str) -> None:
    probe = Probe()
    probe.steam_status = status
    result = run(probe)
    assert len(result.records) == 1
    assert result.records[0].version == "retained-official-web-excerpt-v1"
    assert result.journal.state == "known"
    assert result.journal.collection_receipts[0].outcome is not None
    assert len(probe.web.calls) == 2


@pytest.mark.parametrize("stage", ["search", "extract"])
@pytest.mark.parametrize("failure", ["timeout", "http"])
def test_failed_web_keeps_independent_steam(stage: str, failure: str) -> None:
    probe = Probe()
    if failure == "timeout":
        probe.web.http_timeout = stage
    else:
        probe.web.http_status[stage] = 503
    result = run(probe)
    assert len(result.records) == 1
    assert result.records[0].version == "retained-news-excerpt-v1"
    assert result.web[-1].failure is not None
    assert len(probe.web.calls) == (1 if stage == "search" else 2)


def test_no_substantive_sources_cannot_dispatch_a_model_or_count_success() -> None:
    probe = Probe()
    probe.steam_status = "empty"
    probe.web.empty_search = True
    result = run(probe)
    assert result.records == ()
    assert probe.web.attempt.result is None
    assert all(row.state == "planned" for row in probe.web.attempt.stages[2:])
    with pytest.raises(ValueError, match="absent"):
        result.require_model_wait(probe.web.now())


@pytest.mark.parametrize("revoke", [False, True])
def test_hard_stop_drains_both_and_never_converts_it_to_absence(revoke: bool) -> None:
    probe = Probe()
    probe.block_steam = probe.block_web = True

    async def scenario() -> None:
        async with asyncio.timeout(3):
            pending = asyncio.create_task(probe.run())
            await probe.steam_started.wait()
            await probe.web_started.wait()
            probe.web.revoked = revoke
            probe.web.cancelled = not revoke
            probe.steam_release.set()
            probe.web_release.set()
            with pytest.raises(
                SessionAuthorizationRequired if revoke else ResearchCostUnavailable
            ):
                await pending
        assert probe.web.attempt.result is None
        assert probe.steam.saved.state in {"failed", "uncertain"}
        assert all(row.state == "planned" for row in probe.web.attempt.stages[2:])
        assert not [
            task for task in asyncio.all_tasks() if task is not asyncio.current_task()
        ]

    with probe.web.scope():
        asyncio.run(scenario())


def test_repeated_cancel_drains_started_transport_and_retains_holds() -> None:
    probe = Probe()
    probe.block_steam = probe.block_web = probe.block_cleanup = True

    async def scenario() -> None:
        async with asyncio.timeout(3):
            pending = asyncio.create_task(probe.run())
            await probe.steam_started.wait()
            await probe.web_started.wait()
            pending.cancel()
            await probe.cleanup_started.wait()
            assert not pending.done()
            pending.cancel()
            probe.cleanup_release.set()
            with pytest.raises(asyncio.CancelledError):
                await pending
        assert probe.steam.saved.state == "uncertain"
        assert all(
            row.state == "dispatched" and row.money is None
            for row in probe.web.journals.values()
        )
        assert not [
            task for task in asyncio.all_tasks() if task is not asyncio.current_task()
        ]

    with probe.web.scope():
        asyncio.run(scenario())


@pytest.mark.parametrize("applied", [False, True])
def test_unknown_registration_commit_stops_before_unacknowledged_http(
    applied: bool,
) -> None:
    probe = Probe()
    probe.web.fail_commit = "dispatch"
    probe.web.commit_applies = applied
    with pytest.raises(ResearchCostUncertain):
        run(probe)
    assert probe.web.calls == []
    assert probe.steam.requests == []
    assert len(probe.web.journals) == 1
    journal = next(iter(probe.web.journals.values()))
    assert journal.state == ("dispatched" if applied else "reserved")
    assert journal.money is None


def test_missing_worker_or_preexisting_cancellation_performs_no_work() -> None:
    probe = Probe()
    with pytest.raises(SessionAuthorizationRequired):
        asyncio.run(probe.run())
    probe.web.cancelled = True
    with probe.web.scope(), pytest.raises(ResearchCostUnavailable):
        asyncio.run(probe.run())
    assert probe.web.calls == [] and probe.steam.requests == []
    assert probe.web.journals == {}
    assert probe.steam.saved.revision == 1
