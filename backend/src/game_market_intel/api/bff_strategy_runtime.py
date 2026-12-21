"""Request-owned strategic client; saved reads never create a provider client."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING
from uuid import UUID

from game_market_intel.api.bff_study_host import Host
from game_market_intel.api.bff_study_release import Reconciliation
from game_market_intel.api.request_diagnostics import diagnostic_provider_response
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.strategy_inputs import StrategyRequest
from game_market_intel.services.owned_commercial import OwnedCommercialService
from game_market_intel.services.owned_competition_product import OwnedCompetitionProduct
from game_market_intel.services.owned_market_versions import OwnedMarketVersions
from game_market_intel.services.owned_news import OwnedNewsService
from game_market_intel.services.owned_price_refresh import OwnedPriceRefresh
from game_market_intel.services.owned_strategy import OwnedStrategyService, StrategyView
from game_market_intel.services.paired_report_study import PairedReportStudy
from game_market_intel.services.quality_study import OwnedQualityStudy

if TYPE_CHECKING:
    from game_market_intel.api.bff_lookup_host import Host as LookupHost


@dataclass(frozen=True, slots=True, repr=False)
class BffStrategyRuntime:
    service: OwnedStrategyService
    client_factory: Callable[[], OpenAIClient]
    competition: OwnedCompetitionProduct | None = None
    news: OwnedNewsService | None = None
    commercial: OwnedCommercialService | None = None
    market_versions: OwnedMarketVersions | None = None
    quality_study: OwnedQualityStudy | None = None
    paired_report: PairedReportStudy | None = None
    paired_followup: PairedReportStudy | None = None
    price_refresh: OwnedPriceRefresh | None = None
    saved_quality_study: bool = False
    reader_quality_study: bool = False
    reader_row_study: bool = False
    second_game_study: bool = False
    corrected_game_study: bool = False
    factorio_study: bool = False
    hollow_knight_study: bool = False
    language_finals: bool = False
    final_repair: bool = False
    traditional_final: bool = False
    simplified_repair: bool = False
    traditional_repair: bool = False
    reviewed_reading: bool = False
    cohort_study: bool = False
    valley_review: bool = False
    valley_redelivery: bool = False
    valley_pdf_delivery: bool = False
    valley_quotes: bool = False
    returned_quotes: bool = False
    scoped_finals: bool = False
    scoped_reading: bool = False
    remaining_finals: bool = False
    first_editions: bool = False
    attribution_finals: bool = False
    save_feedback: bool = False
    remaining_editions: bool = False
    valley_passage_repair: bool = False
    factorio_synthesis: bool = False
    factorio_comparison: bool = False
    qualified_feedback: bool = False
    literal_feedback: bool = False
    blind_editions: bool = False
    after_final: bool = False
    edition_scope: bool = False
    prepublication: bool = False
    saved_reading_amendment: bool = False
    reading_continuation: bool = False
    verified_reading: bool = False
    reading_recovery: bool = False
    coverage_editions: bool = False
    controlled_study: Host | Reconciliation | None = None
    exact_lookup: LookupHost | None = None

    def execute(
        self,
        owner: UUID,
        report_id: str,
        request: StrategyRequest,
        *,
        prior: UUID | None,
        cancelled: Callable[[], bool],
        expected_plan_sha256: str | None = None,
    ) -> StrategyView:
        if cancelled() or self.service.available_plan(owner) is None:
            raise RuntimeError("Strategic execution is unavailable.")
        client = self.client_factory()
        close = getattr(client, "close", None)
        if not callable(close):
            raise RuntimeError("Strategic model cleanup is unavailable.")
        try:
            return self.service.execute(
                owner,
                report_id,
                request,
                client=client,
                prior=prior,
                cancelled=cancelled,
                on_response=diagnostic_provider_response,
                expected_plan_sha256=expected_plan_sha256,
            )
        finally:
            close()
