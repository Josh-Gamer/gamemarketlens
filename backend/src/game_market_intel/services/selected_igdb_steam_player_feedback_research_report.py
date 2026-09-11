"""Atomic selected IGDB, Steam Store, and bounded player-feedback report."""

from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Literal

from pydantic import AnyHttpUrl, TypeAdapter

from game_market_intel.config import AppSettings
from game_market_intel.llm.base import ProviderConfigurationError
from game_market_intel.research_reports.fact_budgets import (
    selected_igdb_steam_player_feedback_budget,
)
from game_market_intel.research_reports.models import ResearchReportResult
from game_market_intel.research_reports.providers import (
    ResearchReportSynthesizer,
    StructuredFactExtractor,
)
from game_market_intel.research_reports.providers.factory import (
    create_openai_player_feedback_research_report_providers,
)
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.steam_store_browser_source_projection import (
    build_browser_steam_store_validated_material,
)
from game_market_intel.research_reports.steam_store_source_projection import (
    build_steam_store_validated_material,
)
from game_market_intel.research_reports.steam_user_review_fact_filtering import (
    SteamUserReviewFactFilteringExtractor,
    SteamUserReviewFactFilteringResult,
)
from game_market_intel.research_reports.steam_user_review_source_projection import (
    build_steam_user_review_validated_material,
)
from game_market_intel.services.research_report_execution import (
    InlineResearchReportExecutor,
    ResearchReportSyncExecutor,
)
from game_market_intel.services.research_reports import (
    ResearchReportPipelineError,
    run_research_report_from_validated_materials,
)
from game_market_intel.services.selected_igdb_research_report import (
    IgdbGameProfileSource,
    SelectedIgdbResearchSource,
    build_igdb_validated_material,
)
from game_market_intel.services.selected_igdb_steam_research_report import (
    ProviderFactory,
    SelectedIgdbSteamResearchReportRequest,
    SelectedIgdbSteamResearchSources,
    SteamStoreProductPageSource,
    SteamStoreResearchSource,
)
from game_market_intel.services.steam_browser_handoff import (
    SteamBrowserHandoffCoordinator,
    SteamBrowserResearchComposite,
)
from game_market_intel.sources.igdb_game_profile import (
    IgdbGameProfileSourceService,
    ProjectedIgdbGameProfile,
)
from game_market_intel.sources.steam_store_html import (
    SteamStoreProductPageProjectionV1,
)
from game_market_intel.sources.steam_store_product_page import (
    SteamStoreProductPageError,
    SteamStoreProductPageService,
)
from game_market_intel.sources.steam_user_reviews import (
    ReviewCancelProbe,
    SteamUserReviewsCancelled,
    SteamUserReviewsCollection,
    SteamUserReviewsService,
)

_URL_ADAPTER: TypeAdapter[AnyHttpUrl] = TypeAdapter(AnyHttpUrl)


@dataclass(frozen=True)
class SelectedIgdbSteamPlayerFeedbackResearchReportResult:
    research_sources: SelectedIgdbSteamResearchSources
    review_collection: SteamUserReviewsCollection
    report_result: ResearchReportResult
    review_fact_filtering: SteamUserReviewFactFilteringResult


@dataclass(frozen=True)
class SelectedIgdbSteamPlayerFeedbackResearchReportError(Exception):
    category: Literal[
        "research_report_input",
        "research_report_busy",
        "source_identity_mismatch",
        "source_timeout",
    ]
    message: str
    status_code: int
    field: str | None = None


class SelectedIgdbSteamPlayerFeedbackResearchReportService:
    """Own preflight/direct acquisition and the shared post-page G10B core."""

    def __init__(
        self,
        igdb_source_service: IgdbGameProfileSourceService | IgdbGameProfileSource,
        steam_source_service: SteamStoreProductPageService
        | SteamStoreProductPageSource,
        review_source_service: SteamUserReviewsService,
        settings: AppSettings,
        *,
        openai_client: OpenAIClient | None = None,
        provider_factory: ProviderFactory | None = None,
        executor: ResearchReportSyncExecutor | None = None,
        handoff_coordinator: SteamBrowserHandoffCoordinator | None = None,
        run_guard: threading.Lock | None = None,
    ) -> None:
        self._igdb_source_service = igdb_source_service
        self._steam_source_service = steam_source_service
        self._review_source_service = review_source_service
        self._settings = settings
        self._openai_client = openai_client
        self._provider_factory = provider_factory
        self._executor = (
            executor if executor is not None else InlineResearchReportExecutor()
        )
        self._handoff_coordinator = (
            handoff_coordinator or SteamBrowserHandoffCoordinator()
        )
        self._run_guard = run_guard or threading.Lock()

    @property
    def handoff_coordinator(self) -> SteamBrowserHandoffCoordinator:
        return self._handoff_coordinator

    @property
    def run_guard(self) -> threading.Lock:
        return self._run_guard

    def preflight_providers(
        self,
    ) -> tuple[StructuredFactExtractor, ResearchReportSynthesizer]:
        try:
            if self._settings.research_report_provider != "openai":
                raise ProviderConfigurationError(
                    "Bilingual player-feedback reports require "
                    "GMI_RESEARCH_REPORT_PROVIDER=openai."
                )
            if self._settings.openai_api_key is None:
                raise ProviderConfigurationError(
                    "OPENAI_API_KEY is required for bilingual player-feedback reports."
                )
            if self._settings.research_report_openai_model is None:
                raise ProviderConfigurationError(
                    "GMI_RESEARCH_REPORT_OPENAI_MODEL is required for bilingual "
                    "player-feedback reports."
                )
            if self._provider_factory is not None:
                return self._provider_factory(self._settings)
            return create_openai_player_feedback_research_report_providers(
                self._settings,
                openai_client=self._openai_client,
            )
        except ProviderConfigurationError as exc:
            raise ResearchReportPipelineError(
                str(exc), kind="provider_configuration"
            ) from None
        except Exception:
            raise ResearchReportPipelineError(
                "The bilingual player-feedback provider configuration failed safely.",
                kind="provider_configuration",
            ) from None

    async def run(
        self,
        request: SelectedIgdbSteamResearchReportRequest,
        *,
        cancel_probe: ReviewCancelProbe | None = None,
    ) -> SelectedIgdbSteamPlayerFeedbackResearchReportResult:
        if not self._run_guard.acquire(blocking=False):
            raise SelectedIgdbSteamPlayerFeedbackResearchReportError(
                "research_report_busy",
                "Another selected IGDB and Steam report is active.",
                409,
            )
        try:
            providers = self.preflight_providers()
            profile = await self._igdb_source_service.acquire(request.igdb_id)
            if request.selected_title != profile.title:
                raise SelectedIgdbSteamPlayerFeedbackResearchReportError(
                    "source_identity_mismatch",
                    "The selected game no longer matches the exact IGDB source.",
                    409,
                    "selected_title",
                )
            try:
                steam_projection = await self._steam_source_service.acquire(
                    request.steam_app_id,
                    request.steam_expected_title,
                )
            except SteamStoreProductPageError as exc:
                if exc.category == "source_age_gate_required":
                    self._handoff_coordinator.register_eligibility(
                        SteamBrowserResearchComposite(
                            igdb_id=request.igdb_id,
                            selected_title=request.selected_title,
                            steam_app_id=request.steam_app_id,
                            steam_expected_title=request.steam_expected_title,
                            research_object_revision=request.research_object_revision,
                        )
                    )
                raise
            return await self.run_from_validated_product_page(
                request,
                profile,
                steam_projection,
                providers,
                browser_handoff=False,
                cancel_probe=cancel_probe,
            )
        finally:
            self._run_guard.release()

    async def run_from_validated_product_page(
        self,
        request: SelectedIgdbSteamResearchReportRequest,
        profile: ProjectedIgdbGameProfile,
        steam_projection: SteamStoreProductPageProjectionV1,
        providers: tuple[StructuredFactExtractor, ResearchReportSynthesizer],
        *,
        browser_handoff: bool,
        cancel_probe: ReviewCancelProbe | None,
    ) -> SelectedIgdbSteamPlayerFeedbackResearchReportResult:
        """Shared post-product-page review, trust, and publication core."""

        mismatched_field = (
            "igdb_id"
            if profile.source_game_id != request.igdb_id
            else "selected_title"
            if profile.title != request.selected_title
            else "steam_app_id"
            if steam_projection.steam_app_id != request.steam_app_id
            else "steam_expected_title"
            if steam_projection.validated_title != request.steam_expected_title
            else None
        )
        if mismatched_field is not None:
            raise SelectedIgdbSteamPlayerFeedbackResearchReportError(
                "source_identity_mismatch",
                "The selected IGDB and Steam binding no longer matches its sources.",
                409,
                mismatched_field,
            )
        try:
            collection = await self._review_source_service.collect(
                request.steam_app_id,
                cancel_probe=cancel_probe,
            )
            await _check_cancelled(cancel_probe)
        except SteamUserReviewsCancelled:
            raise SelectedIgdbSteamPlayerFeedbackResearchReportError(
                "source_timeout",
                "The bounded Steam Reviews stage was cancelled safely.",
                504,
            ) from None
        except Exception:
            raise ResearchReportPipelineError(
                "The bounded Steam Reviews source failed safely.",
                kind="unknown_internal",
            ) from None
        research_object, igdb_material = build_igdb_validated_material(
            profile,
            revision=request.research_object_revision,
            two_source=True,
        )
        steam_material = (
            build_browser_steam_store_validated_material(
                research_object, steam_projection
            )
            if browser_handoff
            else build_steam_store_validated_material(research_object, steam_projection)
        )
        review_materials = tuple(
            build_steam_user_review_validated_material(research_object, projection)
            for projection in collection.collected_strata
        )
        materials = (igdb_material, steam_material, *review_materials)
        plan = selected_igdb_steam_player_feedback_budget(review_materials)
        filtering_extractor = SteamUserReviewFactFilteringExtractor(providers[0])
        result = await self._executor.run(
            lambda: run_research_report_from_validated_materials(
                research_object,
                materials,
                filtering_extractor,
                providers[1],
                budget_plan=plan,
                review_collection=collection,
            )
        )
        await _check_cancelled(cancel_probe)
        return SelectedIgdbSteamPlayerFeedbackResearchReportResult(
            research_sources=SelectedIgdbSteamResearchSources(
                igdb_game_profile=SelectedIgdbResearchSource(
                    source_game_id=profile.source_game_id,
                    title=profile.title,
                ),
                steam_store_product_page=SteamStoreResearchSource(
                    steam_app_id=steam_projection.steam_app_id,
                    title=steam_projection.validated_title,
                    canonical_url=_URL_ADAPTER.validate_python(
                        steam_projection.canonical_source_url
                    ),
                ),
            ),
            review_collection=collection,
            report_result=result,
            review_fact_filtering=filtering_extractor.filtering_result,
        )


async def _check_cancelled(cancel_probe: ReviewCancelProbe | None) -> None:
    if cancel_probe is not None and await cancel_probe():
        raise SteamUserReviewsCancelled(
            "The bilingual player-feedback request was cancelled safely."
        )
