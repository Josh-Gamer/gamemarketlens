"""Competition per-request deadlines obey the existing durable queue bound."""

from __future__ import annotations

import asyncio
from contextlib import AbstractAsyncContextManager
from typing import TYPE_CHECKING
from unittest.mock import Mock
from uuid import UUID

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy.orm import Session

from game_market_intel.identity.service import IdentityCredentials
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.services.competition_source_turns import CompetitionSourceTurns
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.services.source_scheduler import (
    SourceScheduler,
    SourceWaitRejected,
    SourceWork,
)
from game_market_intel.sources.competition_history_source import (
    CompetitiveHistorySource,
)
from game_market_intel.sources.competition_profile_source import (
    CompetitiveProfileSource,
)
from game_market_intel.storage.postgresql.source_queue import (
    PostgresqlSourceQueueRepository,
)

if TYPE_CHECKING:
    from test_competition_transport import Ledger, Upstream, plan, source
    from test_strategy_core import NOW
else:
    from tests.unit.test_competition_transport import Ledger, Upstream, plan, source
    from tests.unit.test_strategy_core import NOW


@pytest.mark.parametrize("history", [False, True])
@pytest.mark.parametrize("parent_seconds", [900.0, 45.0])
def test_batch_deadline_does_not_expand_durable_source_allowance(
    history: bool, parent_seconds: float
) -> None:
    async def run() -> None:
        current = plan()
        ledger = Ledger(current)
        session = Mock(spec=Session)
        session.execute.return_value.scalar_one.return_value = {"outcome": "queued"}
        repository = PostgresqlSourceQueueRepository(
            session, current.model_plan.owner_user_id, lambda: None
        )
        admitted: list[SourceWork] = []

        class CheckedScheduler(SourceScheduler):
            def turn(self, work: SourceWork) -> AbstractAsyncContextManager[None]:
                # Use the actual SQL adapter's parameter fence. The SQL response
                # is synthetic; this is not PostgreSQL admission acceptance.
                assert repository.command(work, "enter").outcome == "queued"
                admitted.append(work)
                return super().turn(work)

        scheduler = CheckedScheduler()
        loop = asyncio.get_running_loop()
        started = loop.time()
        parent_deadline = started + parent_seconds
        scheduled = CompetitionSourceTurns(
            SourceAcquisitionGate(scheduler=scheduler),
            current,
            UUID(int=701),
            parent_deadline,
            ledger,
            lambda: None,
        )
        upstream = Upstream(ledger)
        history_calls: list[httpx.Request] = []

        def handle(request: httpx.Request) -> httpx.Response:
            history_calls.append(request)
            return httpx.Response(200, json=[])

        if history:
            await scheduled.history(
                CompetitiveHistorySource(
                    SecretStr("synthetic-key"),
                    transport=httpx.MockTransport(handle),
                    utc_clock=lambda: NOW,
                ),
                current.histories[0],
            )
            assert len(history_calls) == 1
        else:
            await scheduled.profile(source(upstream), current.profiles[0])
            assert upstream.stages == ["token", "validate", "games", "revoke"]
        ended = loop.time()
        assert len(admitted) == 1
        work = admitted[0]
        bound = 102.0 if history else 114.0
        # The other planned turn still needs its full service allowance.
        tail = 24.0 if history else 12.0
        assert min(parent_deadline - tail, started + bound) <= work.deadline
        assert work.deadline <= min(parent_deadline - tail, ended + bound)
        assert work.service_seconds == (12.0 if history else 24.0)
        assert work.purpose == "report"
        assert work.provider == ("itad" if history else "igdb")
        parameters = session.execute.call_args.args[1]
        assert 0 < parameters["remaining"] <= min(parent_seconds - tail, bound) * 1000
        assert parameters["operation"] == UUID(int=701)
        assert parameters["owner"] == current.model_plan.owner_user_id
        assert scheduler.state.active == scheduler.state.waiting == 0

    asyncio.run(run())


@pytest.mark.parametrize("history", [False, True])
def test_remaining_sources_cannot_be_starved_by_first_turn(history: bool) -> None:
    async def run() -> None:
        current = plan()
        ledger = Ledger(current)
        scheduler = SourceScheduler()
        scheduled = CompetitionSourceTurns(
            SourceAcquisitionGate(scheduler=scheduler),
            current,
            UUID(int=701),
            asyncio.get_running_loop().time() + 35,
            ledger,
            lambda: None,
        )
        upstream = Upstream(ledger)
        with pytest.raises(SourceWaitRejected) as error:
            if history:
                await scheduled.history(
                    CompetitiveHistorySource(
                        SecretStr("synthetic-key"),
                        transport=httpx.MockTransport(
                            lambda _: pytest.fail("No HTTP before full source budget")
                        ),
                        utc_clock=lambda: NOW,
                    ),
                    current.histories[0],
                )
            else:
                await scheduled.profile(source(upstream), current.profiles[0])
        assert error.value.reason == "source_budget_insufficient"
        assert not ledger.events and not upstream.stages
        assert scheduler.state.active == scheduler.state.waiting == 0

    asyncio.run(run())


@pytest.mark.parametrize("skip_profile", [False, True])
def test_finished_profiles_leave_available_budget_for_history(
    skip_profile: bool,
) -> None:
    async def run() -> None:
        current = plan()
        ledger = Ledger(current)
        admitted: list[SourceWork] = []

        class CaptureScheduler(SourceScheduler):
            def turn(self, work: SourceWork) -> AbstractAsyncContextManager[None]:
                admitted.append(work)
                return super().turn(work)

        scheduler = CaptureScheduler()
        parent = asyncio.get_running_loop().time() + 45
        scheduled = CompetitionSourceTurns(
            SourceAcquisitionGate(scheduler=scheduler),
            current,
            UUID(int=701),
            parent,
            ledger,
            lambda: None,
        )
        upstream = Upstream(ledger)
        if not skip_profile:
            await scheduled.profile(source(upstream), current.profiles[0])
            assert admitted[0].deadline == parent - 12
        scheduled.finish_profiles()
        with pytest.raises(ResearchCostUnavailable):
            await scheduled.profile(source(upstream), current.profiles[0])
        await scheduled.history(
            CompetitiveHistorySource(
                SecretStr("synthetic-key"),
                transport=httpx.MockTransport(lambda _: httpx.Response(200, json=[])),
                utc_clock=lambda: NOW,
            ),
            current.histories[0],
        )
        assert admitted[-1].deadline == parent
        assert ledger.rows["history-0"].state == "settled"
        assert upstream.stages == (
            [] if skip_profile else ["token", "validate", "games", "revoke"]
        )
        if skip_profile:
            # Closing timing allowance alone cannot fabricate source settlement.
            assert all(
                row.state == "reserved"
                for row in ledger.rows.values()
                if row.call.stage != "history"
            )
        assert scheduler.state.active == scheduler.state.waiting == 0

    asyncio.run(run())


def test_same_collection_cannot_overlap_turns_on_different_providers() -> None:
    async def run() -> None:
        current = plan()
        ledger = Ledger(current)
        upstream = Upstream(ledger)
        scheduler = SourceScheduler()
        scheduled = CompetitionSourceTurns(
            SourceAcquisitionGate(scheduler=scheduler),
            current,
            UUID(int=701),
            asyncio.get_running_loop().time() + 120,
            ledger,
            lambda: None,
        )
        entered, release = asyncio.Event(), asyncio.Event()
        history_calls: list[httpx.Request] = []

        async def profile_response(request: httpx.Request) -> httpx.Response:
            if request.url.path.endswith("/games"):
                entered.set()
                await release.wait()
            return upstream.handle(request)

        def history_response(request: httpx.Request) -> httpx.Response:
            history_calls.append(request)
            return httpx.Response(200, json=[])

        profiles = CompetitiveProfileSource(
            IdentityCredentials("synthetic-client", "synthetic-secret"),
            transport=httpx.MockTransport(profile_response),
            utc_clock=lambda: NOW,
        )
        history = CompetitiveHistorySource(
            SecretStr("synthetic-key"),
            transport=httpx.MockTransport(history_response),
            utc_clock=lambda: NOW,
        )
        active = asyncio.create_task(scheduled.profile(profiles, current.profiles[0]))
        try:
            await asyncio.wait_for(entered.wait(), 5)
            with pytest.raises(ResearchCostUnavailable):
                await scheduled.history(history, current.histories[0])
            with pytest.raises(ResearchCostUnavailable):
                scheduled.finish_profiles()
            assert scheduler.state.active == 1
            before_history = ledger.rows["history-0"].state
            assert not history_calls and before_history == "reserved"
        finally:
            release.set()
            await active
        await scheduled.history(history, current.histories[0])
        assert len(history_calls) == 1
        assert ledger.rows["history-0"].state == "settled"
        assert scheduler.state.active == scheduler.state.waiting == 0

    asyncio.run(run())
