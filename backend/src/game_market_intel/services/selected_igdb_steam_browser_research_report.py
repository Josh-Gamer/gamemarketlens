"""Browser-assisted selected IGDB plus Steam limited report service."""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal

from pydantic import AnyHttpUrl, TypeAdapter

from game_market_intel.research_reports.fact_budgets import (
    selected_igdb_steam_store_budget,
)
from game_market_intel.research_reports.models import ResearchReportResult
from game_market_intel.research_reports.providers import (
    ResearchReportSynthesizer,
    StructuredFactExtractor,
)
from game_market_intel.research_reports.steam_store_browser_source_projection import (
    build_browser_steam_store_validated_material,
)
from game_market_intel.services.research_report_execution import (
    InlineResearchReportExecutor,
    ResearchReportSyncExecutor,
)
from game_market_intel.services.research_reports import (
    run_research_report_from_validated_materials,
)
from game_market_intel.services.selected_igdb_research_report import (
    IgdbGameProfileSource,
    SelectedIgdbResearchSource,
    build_igdb_validated_material,
)
from game_market_intel.services.selected_igdb_steam_research_report import (
    SelectedIgdbSteamResearchSources,
    SteamStoreResearchSource,
)
from game_market_intel.services.steam_browser_handoff import (
    SteamBrowserHandoffCoordinator,
    SteamBrowserSubmission,
)
from game_market_intel.sources.igdb_game_profile import IgdbGameProfileSourceService
from game_market_intel.sources.steam_store_browser_capsule import (
    validate_steam_browser_product_page_url,
    validate_steam_store_browser_capsule,
)
from game_market_intel.sources.steam_store_html import (
    SteamStoreHtmlProjectionError,
    project_steam_store_html,
)

_URL_ADAPTER: TypeAdapter[AnyHttpUrl] = TypeAdapter(AnyHttpUrl)


@dataclass(frozen=True)
class SelectedIgdbSteamBrowserResearchReportResult:
    research_sources: SelectedIgdbSteamResearchSources
    report_result: ResearchReportResult


@dataclass(frozen=True)
class SelectedIgdbSteamBrowserResearchReportError(Exception):
    category: Literal["research_report_busy", "source_identity_mismatch"]
    message: str
    status_code: int


ProviderResolver = Callable[
    [], tuple[StructuredFactExtractor, ResearchReportSynthesizer]
]


class SelectedIgdbSteamBrowserResearchReportService:
    """Consume one pairing, parse one capsule, and reuse the G9B report core."""

    def __init__(
        self,
        igdb_source_service: IgdbGameProfileSourceService | IgdbGameProfileSource,
        coordinator: SteamBrowserHandoffCoordinator,
        provider_resolver: ProviderResolver,
        run_guard: threading.Lock,
        *,
        utc_clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        executor: ResearchReportSyncExecutor | None = None,
    ) -> None:
        self._igdb_source_service = igdb_source_service
        self._coordinator = coordinator
        self._provider_resolver = provider_resolver
        self._run_guard = run_guard
        self._utc_clock = utc_clock
        self._executor = (
            InlineResearchReportExecutor() if executor is None else executor
        )

    async def run(
        self,
        submission: SteamBrowserSubmission,
        page_html: str,
    ) -> SelectedIgdbSteamBrowserResearchReportResult:
        self._coordinator.validate_submission(submission)
        providers = self._provider_resolver()
        if not self._run_guard.acquire(blocking=False):
            raise SelectedIgdbSteamBrowserResearchReportError(
                "research_report_busy",
                "Another limited multi-source report is active.",
                409,
            )
        try:
            self._coordinator.consume_submission(submission)
            validate_steam_browser_product_page_url(
                submission.page_url,
                submission.composite.steam_app_id,
            )
            capsule = validate_steam_store_browser_capsule(page_html)
            try:
                projection = project_steam_store_html(
                    capsule,
                    steam_app_id=submission.composite.steam_app_id,
                    expected_title=submission.composite.steam_expected_title,
                    retrieved_at=self._utc_clock(),
                )
            finally:
                del capsule
                del page_html
            profile = await self._igdb_source_service.acquire(
                submission.composite.igdb_id
            )
            if profile.title != submission.composite.selected_title:
                raise SelectedIgdbSteamBrowserResearchReportError(
                    "source_identity_mismatch",
                    "The selected game no longer matches the exact IGDB source.",
                    409,
                )
            if (
                projection.steam_app_id != submission.composite.steam_app_id
                or projection.validated_title
                != submission.composite.steam_expected_title
            ):
                raise SteamStoreHtmlProjectionError(
                    "source_identity_mismatch",
                    "The browser-supplied Steam page did not match its binding.",
                )
            research_object, igdb_material = build_igdb_validated_material(
                profile,
                revision=submission.composite.research_object_revision,
                two_source=True,
            )
            steam_material = build_browser_steam_store_validated_material(
                research_object,
                projection,
            )
            result = await self._executor.run(
                lambda: run_research_report_from_validated_materials(
                    research_object,
                    (igdb_material, steam_material),
                    providers[0],
                    providers[1],
                    budget_plan=selected_igdb_steam_store_budget(),
                )
            )
            return SelectedIgdbSteamBrowserResearchReportResult(
                research_sources=SelectedIgdbSteamResearchSources(
                    igdb_game_profile=SelectedIgdbResearchSource(
                        source_game_id=profile.source_game_id,
                        title=profile.title,
                    ),
                    steam_store_product_page=SteamStoreResearchSource(
                        steam_app_id=projection.steam_app_id,
                        title=projection.validated_title,
                        canonical_url=_URL_ADAPTER.validate_python(
                            projection.canonical_source_url
                        ),
                    ),
                ),
                report_result=result,
            )
        finally:
            self._run_guard.release()
