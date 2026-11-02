"""Detached A/B/C readback from independently captured model and news journals."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from game_market_intel.research_reports.automatic_collection_plan import (
    bind_discovered_candidates,
    bind_target_collection,
)
from game_market_intel.research_reports.automatic_research_plan import (
    AutomaticResearchPlan,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.saved_event_view import SavedEventView
from game_market_intel.research_reports.strategy_contract import fingerprint
from game_market_intel.research_reports.strategy_news_bundle import NewsStrategyBundle
from game_market_intel.research_reports.strategy_receipt import StrategyReceipt
from game_market_intel.research_reports.strategy_semantic_artifact import (
    SavedSemanticResearch,
)
from game_market_intel.research_reports.strategy_versions import (
    SavedResearch,
    parse_saved,
)
from game_market_intel.storage.commercial_strategy_snapshot import (
    StoredCommercialStrategySnapshot,
)
from game_market_intel.storage.competition_snapshot import StoredCompetitionSnapshot
from game_market_intel.storage.event_snapshot import StoredEventSnapshot
from game_market_intel.storage.news_snapshot import StoredNewsSnapshot
from game_market_intel.storage.report_extension_snapshot import StoredStrategyPayload


@dataclass(frozen=True, slots=True, repr=False)
class StoredNewsStrategySnapshot:
    """No execution authority or IO; capture must occur under current ownership."""

    artifact: StoredStrategyPayload
    news: StoredNewsSnapshot | StoredEventSnapshot
    competition: StoredCompetitionSnapshot | None = None
    execution_payload: bytes | None = None
    commercial: StoredCommercialStrategySnapshot | None = None

    @property
    def reports(self) -> tuple[str, ...]:
        return self.artifact.reports

    @property
    def product(self) -> ProductExecutionContext:
        return self.news.context

    def validate(
        self,
        report_id: str,
        model: StrategyReceipt,
        *,
        canonical: bytes,
        now: datetime | None = None,
    ) -> SavedSemanticResearch:
        current = now if now is not None else datetime.now(UTC)
        lookup = self.artifact.news
        if (
            lookup is None
            or StoredStrategyPayload.capture(self.artifact.payload) != self.artifact
            or lookup.context != self.product
            or model.owner_user_id != self.product.owner_user_id
            or self.news.report_id != report_id
            or self.artifact.competition != (self.competition is not None)
            or self.artifact.commercial != (self.commercial is not None)
        ):
            raise ResearchCostUnavailable()
        news = self.news.validate(canonical, now=current)
        binding = SavedEventView(news).binding
        if lookup.execution_sha256 != binding.execution_sha256:
            raise ResearchCostUnavailable()
        execution = None
        if self.competition is None or self.commercial is not None:
            raw = self.execution_payload
            if type(raw) is not bytes or not 1 <= len(raw) <= 65536:
                raise ResearchCostUnavailable()
            execution = AutomaticResearchPlan.model_validate_json(raw)
            if (
                execution.sha256 != binding.execution_sha256
                or execution.owner_user_id != self.product.owner_user_id
                or execution.attempt_id != self.product.attempt_id
                or execution.request_sha256 != self.product.request_sha256
            ):
                raise ResearchCostUnavailable()
        elif self.execution_payload is not None:
            raise ResearchCostUnavailable()
        commercial = None
        if self.commercial is not None:
            assert execution is not None
            embedded = parse_saved(self.artifact.payload).artifact.bundle
            if not isinstance(embedded, NewsStrategyBundle):
                raise ResearchCostUnavailable()
            commercial = self.commercial.compose(embedded, execution).commercial
        saved: SavedResearch
        if self.competition is not None:
            if (
                model.binding_sha256 != binding.collection_binding_sha256
                or self.competition.artifact != self.artifact
                or self.competition.product != self.product
                or self.competition.collection.binding_sha256
                != binding.collection_binding_sha256
                or fingerprint(
                    [
                        row.model_dump(mode="json")
                        for row in self.competition.collection.collection_receipts
                    ]
                )
                != binding.candidate_receipts_sha256
            ):
                raise ResearchCostUnavailable()
            saved = self.competition.validate(
                report_id, model, now=current, news=news, commercial=commercial
            )
        else:
            # Reconstruct the empty candidate boundary from the independently
            # captured immutable request. Read-time expiry never grants execution
            # and must not invalidate a legitimately retained saved report.
            assert execution is not None
            target = bind_target_collection(
                execution,
                self.product,
                execution.policy,
                report_id=report_id,
                original_sha256=binding.original.content_sha256,
                original_bytes=canonical,
                now=binding.created_at,
            )
            candidate = bind_discovered_candidates(
                execution,
                self.product,
                execution.policy,
                target,
                None,
                now=binding.created_at,
            )
            if (
                target.plan is not None
                or model.binding_sha256 != target.sha256
                or candidate.sha256 != binding.collection_binding_sha256
            ):
                raise ResearchCostUnavailable()
            saved = self.artifact.validate(
                report_id, model, news=news, commercial=commercial
            )
        if (
            not isinstance(saved, SavedSemanticResearch)
            or not isinstance(saved.artifact.bundle, NewsStrategyBundle)
            or saved.artifact.bundle.news != news
            or not news.completed_at <= model.created_at <= saved.artifact.generated_at
            or not saved.artifact.generated_at <= model.updated_at <= current
            or model.updated_at >= self.news.attempt.expires_at
            or model.updated_at
            >= model.created_at + timedelta(seconds=model.plan.deadline_seconds)
        ):
            raise ResearchCostUnavailable()
        # A matching saved document is insufficient: both strategic charges must
        # belong to this same product, operation, model and independently read fee.
        stages = tuple(
            row
            for row in self.news.attempt.stages
            if row.stage in {"strategic_synthesis", "strategic_review"}
        )
        if tuple(row.stage for row in stages) != (
            "strategic_synthesis",
            "strategic_review",
        ):
            raise ResearchCostUnavailable()
        for stage, role, spent in zip(
            stages,
            ("extraction", "synthesis"),
            (model.synthesis_spent, model.review_spent),
            strict=True,
        ):
            bound = stage.execution
            if (
                stage.state != "settled"
                or stage.cost_policy != model.plan.cost
                or stage.actual_units != spent
                or bound is None
                or bound.kind != "strategy"
                or bound.request.operation_id != model.run_id
                or bound.request.stage != role
                or bound.request.model != model.plan.cost.model
            ):
                raise ResearchCostUnavailable()
        saved.require_readable(current)
        return saved
