"""Target-to-candidate handoff; synthetic receipts and acknowledged-store fixture."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import TYPE_CHECKING
from uuid import UUID

import httpx
import pytest
from pydantic import SecretStr

from game_market_intel.research_reports.automatic_collection_plan import (
    AutomaticCollectionBinding,
    append_candidate_receipts,
)
from game_market_intel.research_reports.collection_receipt import (
    CollectionObservation,
    CollectionReceipt,
)
from game_market_intel.research_reports.competition_budget import CompetitionBudget
from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.competition_plan import CompetitionPlan
from game_market_intel.research_reports.cost_policy import (
    ResearchCostUnavailable,
    ResearchCostUncertain,
)
from game_market_intel.services.competition_collection import collect_competition
from game_market_intel.services.competition_source_turns import CompetitionSourceTurns
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.services.source_scheduler import SourceScheduler
from game_market_intel.sources.competition_history_source import (
    CompetitiveHistorySource,
)
from game_market_intel.sources.competition_transport import CollectionAccounting
from game_market_intel.sources.competitive_snapshots import (
    CompetitiveProfileUse,
    RetainedCompetitiveProfile,
)
from game_market_intel.sources.igdb_game_profile import IgdbGameProfileSourceError

if TYPE_CHECKING:
    from test_automatic_research_planning import (
        compile,
        context,
        discovery,
        policy,
        target,
    )
    from test_competition_collection import ProfileFixture, Run, setup
    from test_strategy_core import NOW
else:
    from tests.unit.test_automatic_research_planning import (
        compile,
        context,
        discovery,
        policy,
        target,
    )
    from tests.unit.test_competition_collection import ProfileFixture, Run, setup
    from tests.unit.test_strategy_core import NOW


def finished(binding: AutomaticCollectionBinding) -> tuple[CollectionReceipt, ...]:
    assert binding.plan
    return tuple(
        CollectionReceipt(call=call)
        if call.stage == "history"
        else CollectionReceipt(
            call=call,
            state="settled",
            observation=CollectionObservation(
                status_code=200, received_bytes=12, body_complete=True, elapsed_ms=1
            ),
            spent_usd_nano=0,
        )
        for call in binding.plan.calls
    )


def test_append_preserves_observations_without_recollection() -> None:
    execution = compile(policy(maximum_comparisons=2))
    initial = target(execution)
    prior = finished(initial)
    next_binding, rows = append_candidate_receipts(
        execution,
        context(),
        execution.policy,
        initial,
        prior,
        discovery(initial),
        now=NOW,
    )
    assert next_binding.parent_sha256 == initial.sha256
    assert next_binding.plan
    assert [p.igdb_id for p in next_binding.plan.profiles] == [100, 101, 102]
    for old in prior:
        assert next(row for row in rows if row.call == old.call) is old
    assert len(rows) == len(prior) + 8
    assert all(
        row.state == "reserved"
        for row in rows
        if row.call not in [r.call for r in prior]
    )
    with pytest.raises(ValueError):
        append_candidate_receipts(
            execution,
            context(),
            execution.policy,
            initial,
            rows,
            discovery(initial),
            now=NOW,
        )


@pytest.mark.parametrize("state", ["reserved", "dispatched", "returned", "released"])
def test_unfinished_or_absent_response_cannot_back_discovery(state: str) -> None:
    execution = compile(policy())
    initial = target(execution)
    rows = list(finished(initial))
    original = rows[2]
    rows[2] = CollectionReceipt.model_validate(
        {
            **original.model_dump(),
            "state": state,
            "observation": original.observation if state == "returned" else None,
            "spent_usd_nano": None,
        }
    )
    with pytest.raises(ValueError):
        append_candidate_receipts(
            execution,
            context(),
            execution.policy,
            initial,
            tuple(rows),
            discovery(initial),
            now=NOW,
        )


@pytest.mark.parametrize(
    "failure",
    [
        "missing_cleanup",
        "error_status",
        "incomplete",
        "changed_call",
        "missing_call",
        "early_history",
    ],
)
def test_invalid_inventory_and_cleanup_are_not_silently_released(failure: str) -> None:
    execution = compile(policy())
    initial = target(execution)
    rows = list(finished(initial))
    if failure == "missing_cleanup":
        rows[3] = CollectionReceipt(call=rows[3].call).advance("released")
    elif failure == "missing_call":
        rows.pop(1)
    elif failure == "early_history":
        rows[-1] = rows[-1].advance("dispatched")
    elif failure == "changed_call":
        rows[1] = CollectionReceipt.model_validate(
            {
                **rows[1].model_dump(),
                "call": {**rows[1].call.model_dump(), "request_sha256": "b" * 64},
            }
        )
    else:
        rows[2] = CollectionReceipt.model_validate(
            {
                **rows[2].model_dump(),
                "observation": {
                    "status_code": 503 if failure == "error_status" else 200,
                    "received_bytes": 12,
                    "body_complete": failure != "incomplete",
                    "elapsed_ms": 1,
                },
            }
        )
    with pytest.raises(ValueError):
        append_candidate_receipts(
            execution,
            context(),
            execution.policy,
            initial,
            tuple(rows),
            discovery(initial),
            now=NOW,
        )


def test_failed_target_freezes_no_candidates_and_preserves_history() -> None:
    execution = compile(policy())
    initial = target(execution)
    prior = tuple(
        row
        if row.call.stage == "history"
        else CollectionReceipt(call=row.call).advance("released")
        for row in finished(initial)
    )
    bound, rows = append_candidate_receipts(
        execution, context(), execution.policy, initial, prior, None, now=NOW
    )
    assert bound.plan == initial.plan and rows == prior
    assert bound.discovery_sha256 is None


@pytest.mark.parametrize("owner", [2, 100000])
def test_request_and_owner_cannot_borrow_a_target(owner: int) -> None:
    execution = compile(policy(), owner=owner)
    initial = target(compile(policy()))
    with pytest.raises(ValueError):
        append_candidate_receipts(
            execution,
            context(owner),
            execution.policy,
            initial,
            finished(initial),
            discovery(initial),
            now=NOW,
        )


class Expansion:
    """An in-memory commit fixture, not database or production acceptance."""

    def __init__(self, *, owner: int = 1, failure: str = "") -> None:
        self.execution = compile(policy(maximum_comparisons=2), owner=owner)
        self.initial = target(self.execution)
        assert self.initial.plan
        self.run = Run(self.initial.plan)
        self.calls = 0
        self.failure = failure
        self.entered = asyncio.Event()
        self.release = asyncio.Event()

    async def freeze(self, value: RetainedCompetitiveProfile | None) -> CompetitionPlan:
        self.calls += 1
        bound, rows = append_candidate_receipts(
            self.execution,
            context(self.execution.owner_user_id.int),
            self.execution.policy,
            self.initial,
            tuple(self.run.rows.values()),
            value,
            now=NOW,
        )
        assert bound.plan
        self.entered.set()
        if self.failure == "cancel":
            await self.release.wait()
        if self.failure == "reject":
            raise ResearchCostUnavailable()
        self.run.rows = {row.call.call_id: row for row in rows}
        if self.failure == "unknown":
            raise ResearchCostUncertain()
        return bound.plan


async def exercise(
    expansion: Expansion, profiles: ProfileFixture, scheduler: SourceScheduler
) -> CompetitionBundle:
    base, request, _ = setup(maximum=2)
    initial = expansion.initial.plan
    assert initial
    history = CompetitiveHistorySource(
        SecretStr("synthetic-history"),
        transport=httpx.MockTransport(lambda _: httpx.Response(200, json=[])),
        utc_clock=lambda: NOW,
    )
    return await collect_competition(
        request,
        base,
        initial,
        expansion.run,
        profiles=profiles,
        history=history,
        history_subjects={initial.histories[0].request.sha256: "subject-0"},
        source_gate=SourceAcquisitionGate(scheduler=scheduler),
        operation=UUID(int=900 + expansion.execution.owner_user_id.int),
        source_deadline=asyncio.get_running_loop().time() + 600,
        clock=lambda: NOW,
        check=lambda: None,
        candidate_expansion=expansion,
    )


def test_two_owners_collect_once_per_profile_without_overwriting_inventory() -> None:
    async def run() -> None:
        first, second = Expansion(), Expansion(owner=2)
        profiles_a, profiles_b = ProfileFixture(), ProfileFixture()
        scheduler = SourceScheduler()
        await asyncio.gather(
            exercise(first, profiles_a, scheduler),
            exercise(second, profiles_b, scheduler),
        )
        assert profiles_a.called == profiles_b.called == [100, 101, 102]
        assert first.calls == second.calls == 1
        assert first.run.rows is not second.run.rows
        assert all(row.state == "settled" for row in first.run.rows.values())
        assert scheduler.state.active == scheduler.state.waiting == 0
        with pytest.raises(ValueError):
            await first.freeze(discovery(first.initial))

    asyncio.run(run())


@pytest.mark.parametrize("failure", ["reject", "unknown", "cancel"])
def test_unacknowledged_expansion_never_dispatches_a_candidate(failure: str) -> None:
    async def run() -> None:
        expansion, profiles, scheduler = (
            Expansion(failure=failure),
            ProfileFixture(),
            SourceScheduler(),
        )
        task = asyncio.create_task(exercise(expansion, profiles, scheduler))
        await asyncio.wait_for(expansion.entered.wait(), 5)
        if failure == "cancel":
            task.cancel()
        expected = {
            "reject": ResearchCostUnavailable,
            "unknown": ResearchCostUncertain,
            "cancel": asyncio.CancelledError,
        }[failure]
        with pytest.raises(expected):
            await task
        assert expansion.calls == 1 and profiles.called == [100]
        assert expansion.run.closed
        assert all(
            row.state == "released"
            for key, row in expansion.run.rows.items()
            if not key.startswith("igdb-100-")
        )
        assert scheduler.state.active == scheduler.state.waiting == 0

    asyncio.run(run())


def test_known_target_failure_still_collects_independent_history() -> None:
    class FailedTarget(ProfileFixture):
        async def acquire(
            self,
            current: CompetitionPlan,
            use: CompetitiveProfileUse,
            accounting: CollectionAccounting,
            *,
            check: Callable[[], None],
        ) -> RetainedCompetitiveProfile:
            self.called.append(use.igdb_id)
            for call in current.calls:
                if call.call_id.startswith(f"igdb-{use.igdb_id}-"):
                    await accounting.transition(call, "released")
            raise IgdbGameProfileSourceError(
                "source_upstream", "Synthetic failure.", 503
            )

    async def run() -> None:
        expansion, profiles, scheduler = Expansion(), FailedTarget(), SourceScheduler()
        result = await exercise(expansion, profiles, scheduler)
        assert result.base.evidence and result.histories
        assert result.discovery is None and not result.profiles
        assert any("source_upstream" in row for row in result.collection_limitations)
        assert profiles.called == [100] and expansion.calls == 1
        assert expansion.run.rows["history-0"].state == "settled"
        assert not expansion.run.closed

    asyncio.run(run())


@pytest.mark.parametrize("change", ["owner", "permission", "history", "candidates"])
def test_changed_append_cannot_dispatch_new_calls(change: str) -> None:
    class ChangedExpansion(Expansion):
        async def freeze(
            self, value: RetainedCompetitiveProfile | None
        ) -> CompetitionPlan:
            valid = await super().freeze(value)
            data = valid.model_dump()
            if change == "owner":
                data["model_plan"]["owner_user_id"] = UUID(int=77)
            elif change == "permission":
                data["profiles"][1]["export"] = False
            elif change == "history":
                data["histories"] = ()
                data["deadline_seconds"] = CompetitionBudget(
                    len(valid.profiles), 0
                ).strategy_seconds
            else:
                data["profiles"][1]["igdb_id"] = 888
            return CompetitionPlan.model_validate(data)

    async def run() -> None:
        expansion, profiles, scheduler = (
            ChangedExpansion(),
            ProfileFixture(),
            SourceScheduler(),
        )
        with pytest.raises((ResearchCostUnavailable, ValueError)):
            await exercise(expansion, profiles, scheduler)
        assert profiles.called == [100]
        assert expansion.run.closed
        assert scheduler.state.active == scheduler.state.waiting == 0

    asyncio.run(run())


def test_append_does_not_reset_deadline_or_allow_second_append() -> None:
    async def run() -> None:
        expansion = Expansion()
        current = expansion.initial.plan
        assert current
        gate = SourceAcquisitionGate(scheduler=SourceScheduler())
        deadline = asyncio.get_running_loop().time() + 400
        turns = CompetitionSourceTurns(
            gate, current, UUID(int=990), deadline, expansion.run, lambda: None
        )
        with pytest.raises(ResearchCostUnavailable):
            turns.append_profiles(current)
        await turns.profile(ProfileFixture(), current.profiles[0])
        revised = await expansion.freeze(discovery(expansion.initial))
        turns.append_profiles(revised)
        assert turns._deadline == deadline
        assert "igdb-100" not in turns._remaining
        assert set(turns._remaining) == {"igdb-101", "igdb-102", "history-0"}
        with pytest.raises(ResearchCostUnavailable):
            turns.append_profiles(revised)
        with pytest.raises(ResearchCostUnavailable):
            await turns.profile(ProfileFixture(), current.profiles[0])

    asyncio.run(run())
