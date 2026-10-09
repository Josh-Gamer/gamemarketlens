"""Real elapsed waiting with synthetic providers; not a live latency benchmark."""

import asyncio
from dataclasses import replace
from typing import TYPE_CHECKING

from game_market_intel.api.bff_trial_models import TrialSearchData
from game_market_intel.services.source_acquisition import SourceAcquisitionGate

if TYPE_CHECKING:
    import test_research_trial_policy as fixtures
    from test_private_search_cancellation import REQUEST, DiscoveryAdmission, runtime
    from test_scheduled_identity_sources import ObservedIdentity
    from test_scheduled_preparation_entry import ObservedScheduler, direct
    from test_source_scheduler import work
else:
    from tests.unit import test_research_trial_policy as fixtures
    from tests.unit.test_private_search_cancellation import (
        REQUEST,
        DiscoveryAdmission,
        runtime,
    )
    from tests.unit.test_scheduled_identity_sources import ObservedIdentity
    from tests.unit.test_scheduled_preparation_entry import ObservedScheduler, direct
    from tests.unit.test_source_scheduler import work


def test_real_search_keeps_execution_budget_after_twenty_one_second_wait() -> None:
    async def run() -> None:
        scheduler = ObservedScheduler()
        gate = SourceAcquisitionGate(scheduler=scheduler)
        raw, admission = ObservedIdentity(), DiscoveryAdmission()
        raw.release.set()
        service = replace(runtime(admission, raw), source_gate=gate)
        held, release = asyncio.Event(), asyncio.Event()

        async def slow_report() -> None:
            async with gate.provider(
                replace(
                    work("igdb"),
                    service_seconds=44,
                    deadline=asyncio.get_running_loop().time() + 90,
                )
            ):
                held.set()
                await release.wait()

        report = asyncio.create_task(slow_report())
        await held.wait()
        scheduler.requested.clear()
        try:
            async with direct(service) as facade:
                task = asyncio.create_task(facade.search(fixtures.OWNER, REQUEST))
                await asyncio.wait_for(scheduler.requested.wait(), 2)
                start = asyncio.get_running_loop().time()
                # Exceeds both the discarded 20-second candidate wait and its
                # 41 - 24 = 17-second latest safe IGDB start. No clock is mocked.
                await asyncio.sleep(21)
                assert not task.done() and not raw.calls
                assert scheduler.state.waiting == 1
                assert scheduler.state.providers == ("igdb",)
                release.set()
                result = await asyncio.wait_for(task, 5)
                assert isinstance(result, TrialSearchData)
                assert all(
                    status.status == "completed"
                    for status in result.matches.provider_statuses
                )
                assert raw.calls == ["token", "validate", "games", "revoke"]
                assert raw.token_cap == 4.0
                assert asyncio.get_running_loop().time() - start >= 21
                assert not admission.quarantined
        finally:
            release.set()
            await report
        assert scheduler.state.active == scheduler.state.waiting == 0

    asyncio.run(run())
