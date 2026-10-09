"""Real identity/BFF orchestration with event-injected latency, never live I/O."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from typing import TYPE_CHECKING, Any, cast
from uuid import uuid4

import pytest

from game_market_intel.api.bff_trial_identity import TrialIdentityTransport
from game_market_intel.identity.transport import IdentityHttpResponse
from game_market_intel.identity.wikidata_transport import WikidataHttpResponse
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.services.source_scheduler import (
    SourceScheduler,
    SourceWaitRejected,
)

if TYPE_CHECKING:
    import test_research_trial_policy as fixtures
    from test_private_search_cancellation import (
        REQUEST,
        DiscoveryAdmission,
        PausedIdentity,
        runtime,
    )
    from test_source_scheduler import work
else:
    from tests.unit import test_research_trial_policy as fixtures
    from tests.unit.test_private_search_cancellation import (
        REQUEST,
        DiscoveryAdmission,
        PausedIdentity,
        runtime,
    )
    from tests.unit.test_source_scheduler import work


class ObservedIdentity(PausedIdentity):
    def __init__(self, *, slow_wiki: bool = False) -> None:
        super().__init__("token")
        self.wiki_started = asyncio.Event()
        self.wiki_release = asyncio.Event()
        self.token_cap = 0.0
        if not slow_wiki:
            self.wiki_release.set()

    async def acquire_app_token(
        self, client_id: str, client_secret: str, *, timeout_seconds: float
    ) -> IdentityHttpResponse:
        self.token_cap = timeout_seconds
        return await super().acquire_app_token(
            client_id, client_secret, timeout_seconds=timeout_seconds
        )

    async def search_entities(
        self, game_name: str, language: str, *, timeout_seconds: float
    ) -> WikidataHttpResponse:
        self.wiki_started.set()
        await self.wiki_release.wait()
        return await super().search_entities(
            game_name, language, timeout_seconds=timeout_seconds
        )


def test_actual_search_completes_while_unrelated_report_provider_is_slow() -> None:
    async def run() -> None:
        scheduler = SourceScheduler()
        gate = SourceAcquisitionGate(scheduler=scheduler)
        raw, admission = ObservedIdentity(), DiscoveryAdmission()
        raw.release.set()
        service = replace(runtime(admission, raw), source_gate=gate)
        held, release = asyncio.Event(), asyncio.Event()

        async def report() -> None:
            async with gate.provider(work("steam", purpose="report")):
                held.set()
                await release.wait()

        task = asyncio.create_task(report())
        await held.wait()
        try:
            result = await asyncio.wait_for(service.search(fixtures.OWNER, REQUEST), 3)
            assert result.matches.matches
            assert {s.provider for s in result.matches.provider_statuses} == {
                "igdb",
                "wikidata",
            }
            assert all(
                s.status == "completed" for s in result.matches.provider_statuses
            )
            assert raw.calls == ["token", "validate", "games", "revoke"]
            assert admission.calls[-1] == ("close", {"failed": False})
            assert scheduler.state.active == 1
            assert scheduler.state.providers == ("steam",)
            assert not task.done()
        finally:
            release.set()
            await task
        assert scheduler.state.active == scheduler.state.waiting == 0

    asyncio.run(run())


def test_slow_wikidata_does_not_hold_the_igdb_dispatch_lock() -> None:
    async def run() -> None:
        scheduler = SourceScheduler()
        raw, admission = ObservedIdentity(slow_wiki=True), DiscoveryAdmission()
        service = replace(
            runtime(admission, raw),
            source_gate=SourceAcquisitionGate(scheduler=scheduler),
        )
        task = asyncio.create_task(service.search(fixtures.OWNER, REQUEST))
        try:
            await asyncio.wait_for(raw.wiki_started.wait(), 2)
            # Preserve the real four-second source-name wait; IGDB then falls
            # back while Wikidata is still running, within its five-second cap.
            await asyncio.wait_for(raw.started.wait(), 4.8)
            assert scheduler.state.active == 2
            assert set(scheduler.state.providers) == {"igdb", "wikidata"}
            assert not raw.wiki_release.is_set()
        finally:
            raw.wiki_release.set()
            raw.release.set()
        found = await asyncio.wait_for(task, 3)
        assert found.matches.matches
        assert raw.calls == ["token", "validate", "games", "revoke"]
        assert not admission.quarantined
        assert scheduler.state.active == scheduler.state.waiting == 0

    asyncio.run(run())


def test_provider_clock_starts_after_wait_without_resetting_parent_scope() -> None:
    async def run() -> None:
        scheduler = SourceScheduler()
        gate = SourceAcquisitionGate(scheduler=scheduler)
        raw, admission = ObservedIdentity(), DiscoveryAdmission()
        raw.release.set()
        clock = [100.0]
        service = replace(
            runtime(admission, raw), source_gate=gate, monotonic=lambda: clock[0]
        )
        held, release = asyncio.Event(), asyncio.Event()

        async def report() -> None:
            async with gate.provider(work("igdb", purpose="report")):
                held.set()
                await release.wait()

        first = asyncio.create_task(report())
        await held.wait()
        task = asyncio.create_task(service.search(fixtures.OWNER, REQUEST))
        try:
            async with asyncio.timeout(3):
                while scheduler.state.waiting != 1:
                    await asyncio.sleep(0.001)
            assert not raw.calls
            # Advance only the injected provider execution clock: this is a
            # boundary simulation, not a measurement of real provider latency.
            clock[0] += 30
            release.set()
            await first
            result = await asyncio.wait_for(task, 3)
            assert result.matches.matches
            assert raw.token_cap == 4.0
            assert raw.calls == ["token", "validate", "games", "revoke"]
        finally:
            release.set()
            await first
            if not task.done():
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
        assert scheduler.state.active == scheduler.state.waiting == 0

    asyncio.run(run())


def test_dispatch_rejects_other_operation_and_late_inherited_context() -> None:
    async def run() -> None:
        scheduler = SourceScheduler()
        gate = SourceAcquisitionGate(scheduler=scheduler)
        raw, admission = PausedIdentity("unused"), DiscoveryAdmission()
        transport = TrialIdentityTransport(
            cast(Any, admission),
            fixtures.OWNER,
            raw,
            isolate_provider_failures=True,
            source_gate=gate,
        )
        other = TrialIdentityTransport(
            cast(Any, admission),
            fixtures.OWNER,
            raw,
            isolate_provider_failures=True,
            source_gate=gate,
        )
        wake, child_started = asyncio.Event(), asyncio.Event()

        async def child() -> None:
            transport._require_dispatch("games")
            child_started.set()
            await wake.wait()
            with pytest.raises(SourceWaitRejected, match="source_turn_inactive"):
                await transport.query_games(
                    "synthetic", "synthetic", "", timeout_seconds=1
                )

        deadline = asyncio.get_running_loop().time() + 40
        async with transport.source_scope("igdb", deadline=deadline, purpose="search"):
            with pytest.raises(SourceWaitRejected, match="source_turn_inactive"):
                await other.query_games("synthetic", "synthetic", "", timeout_seconds=1)
            late = asyncio.create_task(child())
            await child_started.wait()
        async with gate.provider(work("igdb", owner=fixtures.OWNER)):
            wake.set()
            await late
            assert scheduler.state.active == 1
        assert not raw.calls and not admission.calls
        assert scheduler.state.active == scheduler.state.waiting == 0

    asyncio.run(run())


@pytest.mark.parametrize("stage", ["token", "validate", "games", "revoke"])
def test_scheduled_disconnect_retains_provider_through_cleanup(stage: str) -> None:
    async def run() -> None:
        scheduler = SourceScheduler()
        gate = SourceAcquisitionGate(scheduler=scheduler)
        raw, admission = PausedIdentity(stage), DiscoveryAdmission()
        service = replace(runtime(admission, raw), source_gate=gate)
        search = asyncio.create_task(service.search(fixtures.OWNER, REQUEST))
        await asyncio.wait_for(raw.started.wait(), 2)
        search.cancel()
        await asyncio.sleep(0)
        search.cancel()
        await asyncio.sleep(0)
        assert not search.done()
        assert "igdb" in scheduler.state.providers
        entered = asyncio.Event()

        async def next_report() -> None:
            async with gate.provider(work("igdb", purpose="report")):
                entered.set()

        following = asyncio.create_task(next_report())
        await asyncio.sleep(0)
        assert not entered.is_set()
        raw.release.set()
        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(search, 3)
        await asyncio.wait_for(following, 3)
        assert entered.is_set()
        assert raw.calls == ["token", "validate", "games", "revoke"]
        assert admission.calls[-1] == ("close", {"failed": False})
        assert not admission.quarantined
        assert scheduler.state.active == scheduler.state.waiting == 0

    asyncio.run(run())


@pytest.mark.parametrize("scope_error", ["owner", "provider", "request", "absent"])
def test_dispatch_guard_preserves_exact_binding(scope_error: str) -> None:
    async def run() -> None:
        scheduler = SourceScheduler()
        item = work()
        with pytest.raises(SourceWaitRejected, match="source_turn_inactive"):
            scheduler.require_dispatch(item.owner, item.provider)
        async with scheduler.turn(item):
            if scope_error == "absent":
                # No rejection for the exact active binding, including child tasks.
                scheduler.require_dispatch(
                    item.owner, item.provider, requests=(item.request,)
                )
            else:
                with pytest.raises(SourceWaitRejected, match="source_turn_inactive"):
                    scheduler.require_dispatch(
                        uuid4() if scope_error == "owner" else item.owner,
                        "wikidata" if scope_error == "provider" else item.provider,
                        requests=(
                            uuid4() if scope_error == "request" else item.request,
                        ),
                    )
        assert scheduler.state.active == 0

    asyncio.run(run())
