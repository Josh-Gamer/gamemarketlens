"""Commercial planning keeps the existing B-to-C identity query and custody.

All collection is synthetic. This does not dispatch Gamalytic or authorize SQL.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import TYPE_CHECKING

import pytest

from game_market_intel.research_reports.automatic_collection_plan import (
    append_candidate_receipts,
)
from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.competition_plan import CompetitionPlan
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.research_reports.uniform_research_policy import (
    UniformResearchPolicy,
)
from game_market_intel.services.source_scheduler import SourceScheduler
from game_market_intel.sources.competition_transport import CollectionAccounting
from game_market_intel.sources.competitive_snapshots import CompetitiveProfileUse
from game_market_intel.sources.igdb_competitive_profile import (
    IgdbCompetitiveProfileAdapter,
)
from game_market_intel.sources.igdb_news_identity import (
    ExternalGameIdentity,
    ExternalGameSource,
    IgdbNewsIdentityAdapter,
    NewsIdentityContent,
    RetainedNewsIdentity,
)

if TYPE_CHECKING:
    from test_automatic_collection_transition import Expansion, exercise, finished
    from test_automatic_gamalytic_planning import gamalytic_policy, news_predecessor
    from test_automatic_research_planning import (
        compile,
        context,
        discovery,
        policy,
        target,
    )
    from test_competition_collection import ProfileFixture, Run
    from test_strategy_core import NOW
else:
    from tests.unit.test_automatic_collection_transition import (
        Expansion,
        exercise,
        finished,
    )
    from tests.unit.test_automatic_gamalytic_planning import (
        gamalytic_policy,
        news_predecessor,
    )
    from tests.unit.test_automatic_research_planning import (
        compile,
        context,
        discovery,
        policy,
        target,
    )
    from tests.unit.test_competition_collection import ProfileFixture, Run
    from tests.unit.test_strategy_core import NOW


class BoundExpansion(Expansion):
    def __init__(self, current: UniformResearchPolicy) -> None:
        super().__init__()
        self.execution = compile(current)
        self.initial = target(self.execution)
        assert self.initial.plan is not None
        self.run = Run(self.initial.plan)


class IdentityProfiles(ProfileFixture):
    """Reuse the bounded source/receipt fixture with explicit cross-ID fields."""

    async def acquire_news_identity(
        self,
        plan: CompetitionPlan,
        use: CompetitiveProfileUse,
        accounting: CollectionAccounting,
        *,
        check: Callable[[], None],
    ) -> RetainedNewsIdentity:
        assert plan.profile_query(use.igdb_id) == (
            IgdbNewsIdentityAdapter().build_query(use.igdb_id)
        )
        retained = await super().acquire(plan, use, accounting, check=check)
        content = NewsIdentityContent(
            profile_sha256=retained.content_sha256,
            igdb_id=use.igdb_id,
            field_state="returned",
            external_games=(
                ExternalGameIdentity(
                    id=use.igdb_id,
                    game=use.igdb_id,
                    uid=str(2000 + use.igdb_id),
                    external_game_source=ExternalGameSource(name="Steam"),
                    locator="/external_games/0",
                ),
            ),
        )
        return RetainedNewsIdentity(
            profile=retained,
            content=content,
            content_sha256=fingerprint(content.model_dump(mode="json")),
        )


@pytest.mark.parametrize("comparisons", [0, 2, 5])
@pytest.mark.parametrize("ongoing", [False, True])
def test_commercial_target_and_candidate_plans_keep_explicit_cross_id_query(
    comparisons: int, ongoing: bool
) -> None:
    current = gamalytic_policy(comparisons=comparisons, ongoing=ongoing)
    execution = compile(current)
    first = target(execution)
    prior = target(compile(news_predecessor(current)))
    assert first.plan is not None and prior.plan is not None
    assert first.plan.version == "strategic-competition-plan-v7"
    assert first.plan.supports_news_identity
    assert first.plan.source_calls == prior.plan.source_calls
    assert first.plan.source_response_bytes == prior.plan.source_response_bytes
    assert first.plan.source_retries == prior.plan.source_retries == 0
    assert first.plan.profile_query(100) == prior.plan.profile_query(100)
    rows = finished(first)
    candidate, appended = append_candidate_receipts(
        execution, context(), current, first, rows, discovery(first), now=NOW
    )
    assert candidate.plan is not None
    assert candidate.plan.version == "strategic-competition-plan-v7"
    for use in candidate.plan.profiles:
        assert candidate.plan.profile_query(use.igdb_id) == (
            IgdbNewsIdentityAdapter().build_query(use.igdb_id)
        )
    for row in rows:
        assert next(item for item in appended if item.call == row.call) is row
    assert len(candidate.plan.profiles) == 1 + min(comparisons, 3)
    assert candidate.parent_sha256 == first.sha256


def test_commercial_collection_retains_profile_bound_steam_identity_bundle() -> None:
    async def run() -> None:
        expansion = BoundExpansion(gamalytic_policy(comparisons=2))
        profiles, scheduler = IdentityProfiles(), SourceScheduler()
        result = await exercise(expansion, profiles, scheduler)
        assert result.schema_version == "strategy_evidence_v3"
        assert result.news_identities is not None
        assert profiles.called == [100, 101, 102] and expansion.calls == 1
        app_ids = [row.disposition(NOW).steam_app_id for row in result.news_identities]
        assert app_ids == [2100, 2101, 2102]
        retained_profiles = tuple(row.profile for row in result.news_identities)
        assert retained_profiles == result.all_profiles
        assert [row.subject_id for row in result.scope.subjects] == [
            "subject-0",
            "igdb-101",
            "igdb-102",
        ]
        assert all(row.state == "settled" for row in expansion.run.rows.values())
        assert scheduler.state.active == scheduler.state.waiting == 0
        assert CompetitionBundle.model_validate_json(result.model_dump_json()) == result

    asyncio.run(run())


def test_legacy_v6_query_bundle_and_serialized_bytes_remain_unchanged() -> None:
    async def run() -> None:
        current = policy(version="uniform-research-policy-v6", maximum_comparisons=2)
        expansion = BoundExpansion(current)
        first = expansion.initial
        assert first.plan is not None
        original_plan = first.plan.model_dump_json()
        assert first.plan.version == "strategic-competition-plan-v6"
        assert not first.plan.supports_news_identity
        assert first.plan.profile_query(100) == (
            IgdbCompetitiveProfileAdapter().build_query(100)
        )
        assert "external_games" not in first.plan.profile_query(100)
        result = await exercise(expansion, ProfileFixture(), SourceScheduler())
        original_bundle = result.model_dump_json()
        assert result.schema_version == "strategy_evidence_v2"
        assert result.news_identities is None
        assert "news_identities" not in result.model_dump()
        target(compile(gamalytic_policy(comparisons=2)))
        assert target(compile(current)).plan == first.plan
        assert CompetitionPlan.model_validate_json(original_plan).model_dump_json() == (
            original_plan
        )
        restored = CompetitionBundle.model_validate_json(original_bundle)
        assert restored.model_dump_json() == original_bundle

    asyncio.run(run())


def test_old_profile_receipts_cannot_authorize_expanded_identity_query() -> None:
    execution = compile(gamalytic_policy(comparisons=2))
    first = target(execution)
    previous = target(
        compile(policy(version="uniform-research-policy-v6", maximum_comparisons=2))
    )
    with pytest.raises(ValueError, match="Target collection"):
        append_candidate_receipts(
            execution,
            context(),
            execution.policy,
            first,
            finished(previous),
            discovery(first),
            now=NOW,
        )
