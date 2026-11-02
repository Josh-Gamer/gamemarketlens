"""Bound commercial phases inside the versioned saved strategic evidence graph.

This boundary reuses saved source results. It neither authenticates SQL custody
nor grants model dispatch; the owning reader must capture both phase seals.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Self

from pydantic import Field, model_validator

from game_market_intel.research_reports.automatic_gamalytic_comparisons import (
    AutomaticGamalyticComparisons,
)
from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.gamalytic_phase_result import (
    GamalyticPhaseResult,
)
from game_market_intel.research_reports.gamalytic_presentation import CommercialChannel
from game_market_intel.research_reports.gamalytic_semantic_material import (
    GamalyticSemanticMaterial,
    project_gamalytic_semantics,
)
from game_market_intel.research_reports.saved_event_view import (
    SavedEventResult,
    SavedEventView,
)
from game_market_intel.research_reports.strategy_contract import StrategyBundle
from game_market_intel.research_reports.strategy_numeric_facts import SubjectName
from game_market_intel.sources.itad_projection import Closed


class CommercialStrategySources(Closed):
    phases: tuple[GamalyticPhaseResult, ...] = Field(min_length=1, max_length=2)

    @model_validator(mode="after")
    def ordered_owned_phases(self) -> Self:
        bindings = tuple(row.binding for row in self.phases)
        names = tuple(row.preview.phase.phase for row in bindings)
        first = bindings[0]
        calls = tuple(call for row in bindings for call in row.calls)
        if (
            names
            not in {
                ("commercial_target",),
                ("commercial_target", "commercial_comparisons"),
            }
            or any(
                (
                    row.owner_user_id,
                    row.attempt_id,
                    row.request_sha256,
                    row.execution_sha256,
                    row.policy_sha256,
                )
                != (
                    first.owner_user_id,
                    first.attempt_id,
                    first.request_sha256,
                    first.execution_sha256,
                    first.policy_sha256,
                )
                for row in bindings
            )
            or len({row.request.subject_id for row in calls}) != len(calls)
            or len({row.request.steam_app_id for row in calls}) != len(calls)
            or (
                len(self.phases) == 2
                and self.phases[0].completed_at > bindings[1].preview.phase.started_at
            )
        ):
            raise ValueError("Commercial phases differ in order, owner or subject.")
        return self

    def require_graph(
        self, base: StrategyBundle | CompetitionBundle, news: SavedEventResult
    ) -> None:
        custody = SavedEventView(news)
        root = base.base if isinstance(base, CompetitionBundle) else base
        first = self.phases[0]
        binding = first.binding
        if (
            len(root.scope.subjects) != 1
            or binding.owner_user_id != news.context.owner_user_id
            or binding.attempt_id != news.context.attempt_id
            or binding.request_sha256 != news.context.request_sha256
            or binding.execution_sha256 != custody.binding.execution_sha256
            or first.completed_at > custody.binding.original.bound_at
            or any(row.completed_at > custody.binding.created_at for row in self.phases)
            or (len(self.phases) == 2 and not isinstance(base, CompetitionBundle))
        ):
            raise ValueError("Commercial material differs from the saved report.")
        # B profiles do not imply permission to collect commercial comparisons.
        # The custody owner must check the exact phase count against the plan.
        if isinstance(base, CompetitionBundle) and len(self.phases) == 2:
            comparison = self.phases[1].binding.preview
            if (
                not isinstance(comparison, AutomaticGamalyticComparisons)
                or comparison.original_sha256 != custody.binding.original.content_sha256
                or comparison.collection_binding_sha256
                != custody.binding.collection_binding_sha256
                or comparison.bundle_sha256 != base.sha256
                or comparison.phase.started_at < base.collected_at
            ):
                raise ValueError("Commercial comparisons differ from saved B custody.")

    def materials(
        self,
        base: StrategyBundle | CompetitionBundle,
        news: SavedEventResult,
        *,
        channel: CommercialChannel,
        now: datetime,
        check: Callable[[], None],
    ) -> tuple[GamalyticSemanticMaterial, ...]:
        check()
        exact = self.model_validate_json(self.model_dump_json())
        exact.require_graph(base, news)
        scope = (
            base.scope_for("model" if channel == "model" else "reader")
            if isinstance(base, CompetitionBundle)
            else base.scope
        )
        names = tuple(
            SubjectName(subject_id=row.subject_id, title=row.title)
            for row in scope.subjects
        )
        return tuple(
            project_gamalytic_semantics(
                row,
                news.context,
                execution_sha256=SavedEventView(news).binding.execution_sha256,
                subjects=names,
                channel=channel,
                now=now,
                check=check,
            )
            for row in exact.phases
        )
