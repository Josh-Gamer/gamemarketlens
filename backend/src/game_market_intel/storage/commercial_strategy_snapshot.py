"""Detached commercial phase bytes captured independently of report prose.

Current authorization belongs to the capture transaction. This object grants no
collection, replay, fee or model authority; parsing occurs after that transaction.
"""

from __future__ import annotations

from dataclasses import dataclass

from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.gamalytic_phase_result import (
    GamalyticPhaseResult,
)
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.strategy_commercial_sources import (
    CommercialStrategySources,
)
from game_market_intel.research_reports.strategy_news_bundle import NewsStrategyBundle


@dataclass(frozen=True, slots=True, repr=False)
class StoredCommercialStrategySnapshot:
    context: ProductExecutionContext
    execution_sha256: str
    phases: tuple[tuple[str, bytes], ...]

    @classmethod
    def capture(
        cls,
        context: ProductExecutionContext,
        execution_sha256: str,
        rows: tuple[tuple[object, object], ...],
    ) -> StoredCommercialStrategySnapshot:
        names = tuple(row[0] for row in rows)
        if (
            names
            not in {
                ("commercial_target",),
                ("commercial_target", "commercial_comparisons"),
            }
            or type(execution_sha256) is not str
            or len(execution_sha256) != 64
            or any(c not in "0123456789abcdef" for c in execution_sha256)
        ):
            raise ResearchCostUnavailable()
        phases = []
        for name, content in rows:
            if (
                type(name) is not str
                or not isinstance(content, (bytes, memoryview))
                or not 1 <= len(content) <= 524288
            ):
                raise ResearchCostUnavailable()
            phases.append((name, bytes(content)))
        return cls(context, execution_sha256, tuple(phases))

    def compose(
        self, base: NewsStrategyBundle, execution: AutomaticResearchPlan
    ) -> NewsStrategyBundle:
        if self.capture(self.context, self.execution_sha256, self.phases) != self:
            raise ResearchCostUnavailable()
        plan = AutomaticResearchPlan.model_validate_json(execution.model_dump_json())
        policy = plan.policy.gamalytic
        if (
            plan.version
            not in {"automatic-research-plan-v6", "automatic-research-plan-v7"}
            or (plan.version == "automatic-research-plan-v7") != base.news_view.mixed
            or policy is None
            or plan.sha256 != self.execution_sha256
            or plan.owner_user_id != self.context.owner_user_id
            or plan.attempt_id != self.context.attempt_id
            or plan.request_sha256 != self.context.request_sha256
            or base.news.context != self.context
            or base.news_view.binding.execution_sha256 != self.execution_sha256
        ):
            raise ResearchCostUnavailable()
        expected = (
            ("commercial_target", "commercial_comparisons")
            if policy.maximum_comparison_details
            else ("commercial_target",)
        )
        if tuple(name for name, _ in self.phases) != expected:
            raise ResearchCostUnavailable()
        sources = CommercialStrategySources(
            phases=tuple(
                GamalyticPhaseResult.model_validate_json(content)
                for _, content in self.phases
            )
        )
        for (name, _), phase in zip(self.phases, sources.phases, strict=True):
            binding = phase.binding
            if (
                binding.preview.phase.phase != name
                or binding.policy_sha256 != plan.policy.sha256
                or binding.owner_user_id != self.context.owner_user_id
                or binding.attempt_id != self.context.attempt_id
                or binding.request_sha256 != self.context.request_sha256
                or binding.execution_sha256 != plan.sha256
                or binding.preview.phase.started_at < plan.created_at
                or binding.preview.phase.deadline_at > plan.deadline_at
                or any(
                    call.permission != plan.collection_permission("gamalytic")
                    or call.supplier_allowance_sha256
                    != policy.supplier_allowance_sha256
                    or call.source_charge != policy.source_charge
                    for call in binding.calls
                )
            ):
                raise ResearchCostUnavailable()
        if base.commercial is not None and base.commercial != sources:
            raise ResearchCostUnavailable()
        return NewsStrategyBundle(
            schema_version="strategy_evidence_v8"
            if base.news_view.mixed
            else "strategy_evidence_v5",
            base=base.base,
            news=base.news,
            commercial=sources,
        )
