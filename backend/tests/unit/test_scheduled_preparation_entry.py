"""The real BFF preparation entry owns one bounded provider-scheduled operation."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from dataclasses import replace
from typing import TYPE_CHECKING, Literal, cast

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from game_market_intel.api.bff_direct_research_runtime import (
    BffDirectResearchRuntime,
    build_direct_research_runtime,
)
from game_market_intel.api.bff_joint_identity import JointIdentityData
from game_market_intel.api.bff_trial_runtime import BffTrialResearch
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.services.source_budgets import PREPARATION_SCOPE_SECONDS
from game_market_intel.services.source_scheduler import (
    SourceScheduler,
    SourceWaitRejected,
    SourceWork,
)

if TYPE_CHECKING:
    import test_neutral_trial_entry as neutral
    import test_research_trial_policy as fixtures
    from test_bff_auth_api import ProtocolTransport
    from test_bff_direct_research_runtime import (
        SyntheticModel,
        SyntheticSources,
        research_dependencies,
    )
    from test_bff_report_history_api import ReportMemory
    from test_private_search_cancellation import (
        DiscoveryAdmission,
        PausedIdentity,
        runtime,
    )
    from test_source_scheduler import work
else:
    from tests.integration.test_bff_auth_api import ProtocolTransport
    from tests.integration.test_bff_report_history_api import ReportMemory
    from tests.unit import test_neutral_trial_entry as neutral
    from tests.unit import test_research_trial_policy as fixtures
    from tests.unit.test_bff_direct_research_runtime import (
        SyntheticModel,
        SyntheticSources,
        research_dependencies,
    )
    from tests.unit.test_private_search_cancellation import (
        DiscoveryAdmission,
        PausedIdentity,
        runtime,
    )
    from tests.unit.test_source_scheduler import work


class ObservedScheduler(SourceScheduler):
    def __init__(self) -> None:
        super().__init__()
        self.work: list[SourceWork] = []
        self.requested = asyncio.Event()

    def turn(self, work: SourceWork) -> AbstractAsyncContextManager[None]:
        self.work.append(work)
        self.requested.set()
        return super().turn(work)


def preparation(
    scheduler: SourceScheduler,
) -> tuple[BffTrialResearch, neutral.PreparedAdmission, PausedIdentity]:
    admission, raw = neutral.PreparedAdmission(), PausedIdentity("token")
    raw.release.set()
    template = neutral.runtime(admission)
    service = replace(
        runtime(cast(DiscoveryAdmission, admission), raw),
        resources=template.resources,
        wikidata_identity=template.wikidata_identity,
        source_gate=SourceAcquisitionGate(scheduler=scheduler),
    )
    return service, admission, raw


@asynccontextmanager
async def direct(service: BffTrialResearch) -> AsyncIterator[BffDirectResearchRuntime]:
    memory = ReportMemory()
    auth = ProtocolTransport(
        rsa.generate_private_key(public_exponent=65537, key_size=2048), memory
    )
    history = await memory.build(auth)
    model = SyntheticModel()
    facade = build_direct_research_runtime(
        history, **research_dependencies(SyntheticSources(), model)
    )
    object.__setattr__(facade, "_trial", service)
    try:
        yield facade
        assert not model.calls
    finally:
        await facade.aclose(clear_supplements=False)
        await history.aclose()


@pytest.mark.parametrize("source", ["Steam", "Wikidata"])
def test_preparation_entry_bypasses_whole_operation_lock_and_keeps_parent_deadline(
    source: Literal["Steam", "Wikidata"],
) -> None:
    async def run() -> None:
        scheduler = ObservedScheduler()
        service, admission, raw = preparation(scheduler)
        held, release = asyncio.Event(), asyncio.Event()

        async def slow_report() -> None:
            async with service.source_gate.provider(work("igdb")):
                held.set()
                await release.wait()

        report = asyncio.create_task(slow_report())
        await held.wait()
        try:
            async with direct(service) as facade:
                before = asyncio.get_running_loop().time()
                result = await asyncio.wait_for(
                    facade.prepare_trial(fixtures.OWNER, neutral.selection(source)), 3
                )
                after = asyncio.get_running_loop().time()
                assert isinstance(result, JointIdentityData)
                assert result.bound_streams == (
                    ("steam_store", "steam_reviews")
                    if source == "Steam"
                    else ("wikidata",)
                )
                turns = [row for row in scheduler.work if row.owner == fixtures.OWNER]
                assert turns and len({row.deadline for row in turns}) == 1
                assert before + PREPARATION_SCOPE_SECONDS <= turns[0].deadline
                assert turns[0].deadline <= after + PREPARATION_SCOPE_SECONDS
                assert all(row.purpose == "prepare" for row in turns)
                assert len(admission.scopes) == 1 and not raw.calls
                assert scheduler.state.providers == ("igdb",)
                assert not report.done()
        finally:
            release.set()
            await report
        assert scheduler.state.active == scheduler.state.waiting == 0

    asyncio.run(run())


def test_disconnected_preparation_drains_same_request_without_replay() -> None:
    async def run() -> None:
        scheduler = ObservedScheduler()
        service, admission, raw = preparation(scheduler)
        held, release = asyncio.Event(), asyncio.Event()

        async def slow_report() -> None:
            async with service.source_gate.provider(work("steam")):
                held.set()
                await release.wait()

        report = asyncio.create_task(slow_report())
        await held.wait()
        scheduler.requested.clear()
        try:
            async with direct(service) as facade:
                task = asyncio.create_task(
                    facade.prepare_trial(fixtures.OWNER, neutral.selection("Steam"))
                )
                await asyncio.wait_for(scheduler.requested.wait(), 2)
                assert scheduler.state.waiting == 1
                task.cancel()
                await asyncio.sleep(0)
                assert not task.done() and not admission.scopes
                release.set()
                with pytest.raises(asyncio.CancelledError):
                    await asyncio.wait_for(task, 3)
                assert len(admission.scopes) == 1 and not raw.calls
                turns = [row for row in scheduler.work if row.owner == fixtures.OWNER]
                assert [row.provider for row in turns] == [
                    "steam",
                    "opencritic",
                    "itad",
                ]
                assert len({row.request for row in turns}) == 3
                assert len({row.deadline for row in turns}) == 1
        finally:
            release.set()
            await report
        assert scheduler.state.active == scheduler.state.waiting == 0

    asyncio.run(run())


def test_preparation_does_not_dispatch_when_lifecycle_cannot_fit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "game_market_intel.api.bff_direct_research_runtime.PREPARATION_SCOPE_SECONDS",
        1.0,
    )

    async def run() -> None:
        scheduler = ObservedScheduler()
        service, admission, raw = preparation(scheduler)
        async with direct(service) as facade:
            with pytest.raises(SourceWaitRejected, match="source_budget_insufficient"):
                await facade.prepare_trial(fixtures.OWNER, neutral.selection("Steam"))
        assert not admission.scopes and not raw.calls
        assert admission.calls == [("begin", {}), ("close", {"failed": False})]
        assert scheduler.state.active == scheduler.state.waiting == 0

    asyncio.run(run())
