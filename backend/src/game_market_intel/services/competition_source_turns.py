"""Per-source competition turns on the application's existing fair scheduler."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from uuid import UUID, uuid5

from game_market_intel.research_reports.collection_receipt import (
    CollectionObservation,
    CollectionState,
)
from game_market_intel.research_reports.competition_plan import (
    CollectionCall,
    CompetitionPlan,
    PlannedHistory,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.services.source_acquisition import SourceAcquisitionGate
from game_market_intel.services.source_scheduler import WAIT_SECONDS
from game_market_intel.source_scheduling import SourceProvider, SourceWork
from game_market_intel.sources.competition_history_source import (
    CompetitiveHistorySource,
)
from game_market_intel.sources.competition_profile_source import (
    CompetitiveProfileSource,
    ProfileUnavailable,
)
from game_market_intel.sources.competition_transport import CollectionAccounting
from game_market_intel.sources.competitive_snapshots import (
    CompetitiveProfileUse,
    RetainedCompetitiveProfile,
)
from game_market_intel.sources.igdb_game_profile import OVERALL_TIMEOUT_SECONDS
from game_market_intel.sources.igdb_language_profile import RetainedLanguageProfile
from game_market_intel.sources.igdb_news_identity import (
    RetainedNewsIdentity,
)
from game_market_intel.sources.itad_history_contract import HistorySnapshot


class TurnAccounting:
    """Only the exact planned calls can dispatch in this provider turn.

    Returned observations may still be durably recorded after cancellation.
    Cleanup ignores the user's cancellation but never an expired dispatch fence.
    The underlying owner adapter must await each short database operation.
    """

    def __init__(
        self,
        gate: SourceAcquisitionGate,
        work: SourceWork,
        calls: tuple[CollectionCall, ...],
        accounting: CollectionAccounting,
        target: int | None = None,
    ) -> None:
        self.target = target
        self._gate, self._work = gate, work
        self._calls, self._accounting = calls, accounting

    def profile_binding(
        self, plan: CompetitionPlan, use: CompetitiveProfileUse
    ) -> tuple[UUID, int, str]:
        from game_market_intel.services.competition_accounting import (
            CompetitionCollectionAccounting,
        )

        parent = self._accounting
        operation = self._work.operation
        if (
            not isinstance(parent, CompetitionCollectionAccounting)
            or operation is None
            or self.target not in {row.igdb_id for row in plan.profiles}
            or self.target is None
            or use not in plan.profiles
            or self._work.step != f"competition-igdb-{use.igdb_id}"
            or tuple(row.stage for row in self._calls)
            != ("token", "validate", "games", "revoke")
        ):
            raise ResearchCostUnavailable()
        for row in self._calls:
            self.require_dispatch(row)
        return operation, self.target, parent.provider_binding(operation, plan)

    def require_dispatch(self, call: CollectionCall) -> None:
        if call not in self._calls:
            raise ResearchCostUnavailable()
        self._gate.require_dispatch(
            self._work.owner, self._work.provider, requests=(self._work.request,)
        )
        self._accounting.require_dispatch(call)

    async def transition(
        self,
        call: CollectionCall,
        state: CollectionState,
        observation: CollectionObservation | None = None,
    ) -> None:
        if call not in self._calls:
            raise ResearchCostUnavailable()
        if state == "dispatched":
            self.require_dispatch(call)
        await self._accounting.transition(call, state, observation)


class CompetitionSourceTurns:
    """Yield between exact profiles/history requests, never hold a batch turn.

    The parent provides the source deadline after reserving time for remaining
    model/save stages. This adapter cannot extend it or create another event loop.
    Durable admission must bind these steps to the owner's parent operation.
    """

    def __init__(
        self,
        gate: SourceAcquisitionGate,
        plan: CompetitionPlan,
        operation: UUID,
        deadline: float,
        accounting: CollectionAccounting,
        check: Callable[[], None],
        *,
        target: int | None = None,
    ) -> None:
        self._target = target
        if not gate.scheduled or type(operation) is not UUID or operation.int == 0:
            raise ResearchCostUnavailable()
        self._gate, self._plan, self._operation = gate, plan, operation
        self._deadline, self._accounting, self._check = deadline, accounting, check
        self._remaining = {
            **{
                f"igdb-{use.igdb_id}": OVERALL_TIMEOUT_SECONDS + 4.0
                for use in plan.profiles
            },
            **{f"history-{index}": 12.0 for index, _ in enumerate(plan.histories)},
        }
        self._acquiring = False
        self._profiles_closed = False
        self._profiles_expanded = False

    def _work(
        self, step: str, provider: SourceProvider, service_seconds: float
    ) -> SourceWork:
        self._check()
        if self._acquiring:
            raise ResearchCostUnavailable()
        # A batch deadline is not a larger individual source-queue allowance.
        # Preserve the complete service allowance of every later planned turn.
        later_seconds = sum(
            seconds for pending, seconds in self._remaining.items() if pending != step
        )
        turn_deadline = min(
            self._deadline - later_seconds,
            asyncio.get_running_loop().time()
            + WAIT_SECONDS["report"]
            + service_seconds,
        )
        work = SourceWork(
            owner=self._plan.model_plan.owner_user_id,
            request=uuid5(self._operation, "competition:" + step),
            provider=provider,
            purpose="report",
            deadline=turn_deadline,
            service_seconds=service_seconds,
            operation=self._operation,
            step="competition-" + step,
        )
        work.validate()
        return work

    async def skip_target(self, igdb_id: int) -> None:
        """Acknowledge only the unused discovery calls before an empty append."""
        self._check()
        step = f"igdb-{igdb_id}"
        plan = self._plan
        if (
            self._acquiring
            or self._profiles_closed
            or self._profiles_expanded
            or not plan.supports_collection_lifecycle
            or len(plan.profiles) != 1
            or plan.profiles[0].igdb_id != igdb_id
            or step not in self._remaining
        ):
            raise ResearchCostUnavailable()
        calls = tuple(row for row in plan.calls if row.stage != "history")
        self._acquiring = True
        try:
            await self._release_profile(step, calls)
            self._remaining.pop(step)
        finally:
            self._acquiring = False

    async def _release_profile(
        self, step: str, calls: tuple[CollectionCall, ...]
    ) -> None:
        if tuple((row.call_id, row.stage) for row in calls) != tuple(
            (f"{step}-{stage}", stage)
            for stage in ("token", "validate", "games", "revoke")
        ):
            raise ResearchCostUnavailable()
        for call in calls:
            self._check()
            await self._accounting.transition(call, "released")

    def append_profiles(self, plan: CompetitionPlan) -> None:
        """Adopt an acknowledged candidate inventory without resetting timing.

        Only one target-to-candidates append is allowed, between provider turns.
        The caller owns durable binding; this scheduler preserves the original
        deadline, consumed target and unchanged price-history turns.
        """
        prior = self._plan
        if (
            self._acquiring
            or self._profiles_closed
            or self._profiles_expanded
            or not prior.supports_collection_lifecycle
            or len(prior.profiles) != 1
            or f"igdb-{prior.profiles[0].igdb_id}" in self._remaining
            or plan.profiles[:1] != prior.profiles
            or plan.model_dump(exclude={"profiles", "deadline_seconds"})
            != prior.model_dump(exclude={"profiles", "deadline_seconds"})
            or any(
                use.model_dump(exclude={"igdb_id"})
                != prior.profiles[0].model_dump(exclude={"igdb_id"})
                for use in plan.profiles[1:]
            )
        ):
            raise ResearchCostUnavailable()
        self._check()
        self._remaining.update(
            {
                f"igdb-{use.igdb_id}": OVERALL_TIMEOUT_SECONDS + 4.0
                for use in plan.profiles[1:]
            }
        )
        self._plan = plan
        self._profiles_expanded = True

    def finish_profiles(self) -> None:
        """Release only unused timing allowance after candidate selection ends."""
        if self._acquiring:
            raise ResearchCostUnavailable()
        self._profiles_closed = True
        self._remaining = {
            step: seconds
            for step, seconds in self._remaining.items()
            if step.startswith("history-")
        }

    async def profile(
        self, source: CompetitiveProfileSource, use: CompetitiveProfileUse
    ) -> RetainedCompetitiveProfile:
        if self._plan.supports_news_identity:
            raise ResearchCostUnavailable()
        result = await self._profile(source, use)
        if not isinstance(result, RetainedCompetitiveProfile):
            raise ResearchCostUnavailable()
        return result

    async def news_identity(
        self, source: CompetitiveProfileSource, use: CompetitiveProfileUse
    ) -> RetainedNewsIdentity:
        if (
            not self._plan.supports_news_identity
            or self._plan.supports_language_profile
        ):
            raise ResearchCostUnavailable()
        result = await self._profile(source, use)
        if not isinstance(result, RetainedNewsIdentity):
            raise ResearchCostUnavailable()
        return result

    async def language_profile(
        self, source: CompetitiveProfileSource, use: CompetitiveProfileUse
    ) -> RetainedLanguageProfile:
        if not self._plan.supports_language_profile:
            raise ResearchCostUnavailable()
        result = await self._profile(source, use)
        if not isinstance(result, RetainedLanguageProfile):
            raise ResearchCostUnavailable()
        return result

    async def _profile(
        self, source: CompetitiveProfileSource, use: CompetitiveProfileUse
    ) -> RetainedCompetitiveProfile | RetainedNewsIdentity | RetainedLanguageProfile:
        if (
            self._profiles_closed
            or use not in self._plan.profiles
            or (
                self._profiles_expanded and f"igdb-{use.igdb_id}" not in self._remaining
            )
        ):
            raise ResearchCostUnavailable()
        work = self._work(f"igdb-{use.igdb_id}", "igdb", OVERALL_TIMEOUT_SECONDS + 4.0)
        calls = tuple(
            row
            for row in self._plan.calls
            if row.call_id.startswith(f"igdb-{use.igdb_id}-")
        )
        self._acquiring = True
        try:
            async with self._gate.provider(work):
                self._check()
                accounting = TurnAccounting(
                    self._gate, work, calls, self._accounting, self._target
                )
                try:
                    if self._plan.supports_language_profile:
                        return await source.acquire_language_profile(
                            self._plan, use, accounting, check=self._check
                        )
                    elif self._plan.supports_news_identity:
                        return await source.acquire_news_identity(
                            self._plan, use, accounting, check=self._check
                        )
                    return await source.acquire(
                        self._plan, use, accounting, check=self._check
                    )
                except ProfileUnavailable:
                    if source.reviewed is None:
                        raise ResearchCostUnavailable() from None
                    # Exit normally so a lost scheduler close cannot be hidden
                    # by the pre-claim refusal. Release only this unused turn.
            await self._release_profile(f"igdb-{use.igdb_id}", calls)
            raise ProfileUnavailable()
        finally:
            self._remaining.pop(f"igdb-{use.igdb_id}", None)
            self._acquiring = False

    async def history(
        self, source: CompetitiveHistorySource, history: PlannedHistory
    ) -> HistorySnapshot:
        if history not in self._plan.histories:
            raise ResearchCostUnavailable()
        index = self._plan.histories.index(history)
        call = next(
            row for row in self._plan.calls if row.call_id == f"history-{index}"
        )
        work = self._work(f"history-{index}", "itad", call.timeout_seconds + 4.0)
        self._acquiring = True
        try:
            async with self._gate.provider(work):
                self._check()
                accounting = TurnAccounting(self._gate, work, (call,), self._accounting)
                return await source.acquire(
                    self._plan, history, accounting, check=self._check
                )
        finally:
            self._remaining.pop(f"history-{index}", None)
            self._acquiring = False
