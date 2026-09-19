"""Protected ITAD family over one fresh IGDB profile and its existing narrative."""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass

from game_market_intel.config import AppSettings
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.services.research_report_execution import (
    ResearchReportSyncExecutor,
)
from game_market_intel.services.selected_igdb_research_report import (
    IgdbGameProfileSource,
    ProviderFactory,
    SelectedIgdbResearchReportRequest,
    SelectedIgdbResearchReportResult,
    SelectedIgdbResearchReportService,
)
from game_market_intel.sources.igdb_game_profile import (
    ItadBoundIgdbGameProfile,
    ProjectedIgdbGameProfile,
)
from game_market_intel.sources.itad_prices import ItadPriceSource, ItadSourceError
from game_market_intel.sources.itad_projection import ItadBinding, ItadSnapshot


class _AcquiredProfile:
    """Only the old typed IGDB projection is exposed to the narrative service."""

    def __init__(self, profile: ItadBoundIgdbGameProfile) -> None:
        self._profile = ProjectedIgdbGameProfile(
            source_game_id=profile.source_game_id,
            title=profile.title,
            canonical_url=profile.canonical_url,
            retrieved_at=profile.retrieved_at,
            content_text=profile.content_text,
            structured_projection=profile.structured_projection,
            limitation_events=profile.limitation_events,
        )

    async def acquire(self, igdb_id: int) -> ProjectedIgdbGameProfile:
        if igdb_id != self._profile.source_game_id:
            raise ItadSourceError("itad_identity_mismatch")
        return self._profile


@dataclass(frozen=True)
class SelectedIgdbItadResult:
    narrative: SelectedIgdbResearchReportResult
    snapshot: ItadSnapshot


class SelectedIgdbItadReportService:
    def __init__(
        self,
        igdb: IgdbGameProfileSource,
        itad: ItadPriceSource,
        settings: AppSettings,
        *,
        steam_app_id: int,
        openai_client: OpenAIClient | None = None,
        provider_factory: ProviderFactory | None = None,
        executor: ResearchReportSyncExecutor | None = None,
    ) -> None:
        self._igdb, self._itad, self._settings = igdb, itad, settings
        self._steam_app_id, self._client = steam_app_id, openai_client
        self._providers, self._executor = provider_factory, executor

    async def run(
        self,
        request: SelectedIgdbResearchReportRequest,
        *,
        expected_binding: ItadBinding | None = None,
    ) -> SelectedIgdbItadResult:
        profile = await self._igdb.acquire(request.igdb_id)
        if (
            type(profile) is not ItadBoundIgdbGameProfile
            or profile.source_game_id != request.igdb_id
            or profile.steam_app_id != self._steam_app_id
            or unicodedata.normalize("NFC", profile.title).casefold()
            != unicodedata.normalize("NFC", request.selected_title).casefold()
        ):
            raise ItadSourceError("itad_identity_mismatch")
        snapshot = await self._itad.acquire(
            igdb_id=profile.source_game_id,
            steam_app_id=profile.steam_app_id,
            title=profile.title,
            revision=request.research_object_revision,
            expected_itad_id=expected_binding.itad_id if expected_binding else None,
        )
        if expected_binding is not None and snapshot.binding != expected_binding:
            raise ItadSourceError("itad_identity_mismatch")
        # Both model stages follow validation and reuse the acquired profile.
        narrative = await SelectedIgdbResearchReportService(
            _AcquiredProfile(profile),
            self._settings,
            openai_client=self._client,
            provider_factory=self._providers,
            executor=self._executor,
        ).run(request)
        return SelectedIgdbItadResult(narrative, snapshot)
