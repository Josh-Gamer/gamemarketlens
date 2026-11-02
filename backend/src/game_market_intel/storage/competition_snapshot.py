"""Protected V2 saved read proof with independent source and model lifecycles."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from game_market_intel.research_reports.competition_artifact import SavedCompetition
from game_market_intel.research_reports.competition_bundle import CompetitionBundle
from game_market_intel.research_reports.competition_collection_run import (
    CompetitionCollectionRun,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.product_execution import ProductExecutionContext
from game_market_intel.research_reports.saved_event_view import SavedEventResult
from game_market_intel.research_reports.strategy_commercial_sources import (
    CommercialStrategySources,
)
from game_market_intel.research_reports.strategy_news_bundle import NewsStrategyBundle
from game_market_intel.research_reports.strategy_receipt import StrategyReceipt
from game_market_intel.research_reports.strategy_semantic_artifact import (
    SavedSemanticResearch,
)
from game_market_intel.research_reports.strategy_versions import (
    parse_saved,
    validate_saved_protocol,
)
from game_market_intel.storage.report_extension_snapshot import StoredStrategyPayload


@dataclass(frozen=True, slots=True, repr=False)
class StoredCompetitionSnapshot:
    """No execution authority; retained source bytes must match the saved graph.

    Capture uses a current authenticated transaction. Full parsing happens after
    it closes. Execution grants/deadlines are historical, not saved-read leases.
    A caller releasing a product must recapture under the existing journal lock.
    """

    artifact: StoredStrategyPayload
    collection_payload: bytes
    collection: CompetitionCollectionRun
    product: ProductExecutionContext

    @property
    def reports(self) -> tuple[str, ...]:
        return self.artifact.reports

    def validate(
        self,
        report_id: str,
        model: StrategyReceipt,
        *,
        now: datetime | None = None,
        news: SavedEventResult | None = None,
        commercial: CommercialStrategySources | None = None,
    ) -> SavedCompetition | SavedSemanticResearch:
        current = now if now is not None else datetime.now(UTC)
        source = self.collection
        payload = self.artifact
        if (
            not payload.competition
            or type(self.collection_payload) is not bytes
            or not 0 < len(self.collection_payload) <= 1_048_576
            or len(payload.payload) > model.plan.saved_artifact_bytes
            or source.state != "collected"
            or model.state != "completed"
            or source.run_id != model.run_id
            or model.run_id != payload.selected
            or source.owner_user_id != model.owner_user_id
            or self.product.owner_user_id != model.owner_user_id
            or source.report_id != report_id
            or model.report_id != report_id
            or source.plan.model_plan != model.plan
            or source.binding_sha256 != model.binding_sha256
            or model.artifact_sha256 != hashlib.sha256(payload.payload).hexdigest()
            or source.bundle_sha256
            != hashlib.sha256(self.collection_payload).hexdigest()
        ):
            raise ResearchCostUnavailable()
        bundle = CompetitionBundle.model_validate_json(self.collection_payload)
        saved = parse_saved(payload.payload)
        if not isinstance(saved, (SavedCompetition, SavedSemanticResearch)):
            raise ResearchCostUnavailable()
        validate_saved_protocol(saved, model.plan)
        saved_bundle = saved.artifact.bundle
        payload.require_sources(saved_bundle, news, commercial)
        if isinstance(saved_bundle, NewsStrategyBundle):
            saved_bundle = saved_bundle.base
        if (
            saved_bundle != bundle
            or bundle.sha256 != source.bundle_sha256
            or saved.artifact.analysis_id != "strategy-" + model.run_id.hex
            or tuple(s.original_report_id for s in bundle.base.scope.subjects)
            != payload.reports
            or not payload.reports
            or payload.reports[0] != report_id
            or source.closed_at is None
            or not source.created_at <= bundle.collected_at <= source.closed_at
            or not source.closed_at <= model.created_at <= saved.artifact.generated_at
            or not saved.artifact.generated_at <= model.updated_at
            or model.updated_at
            >= (
                model.created_at + timedelta(seconds=model.plan.deadline_seconds)
                if news is not None
                else source.created_at + timedelta(seconds=source.plan.deadline_seconds)
            )
        ):
            raise ResearchCostUnavailable()
        bundle.require_retained(current)
        return saved
