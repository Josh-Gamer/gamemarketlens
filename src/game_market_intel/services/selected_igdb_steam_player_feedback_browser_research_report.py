"""Browser-assisted product-page continuation for the G10B report core."""

from __future__ import annotations

import threading
from collections.abc import Callable
from datetime import UTC, datetime

from game_market_intel.services.selected_igdb_research_report import (
    IgdbGameProfileSource,
)
from game_market_intel.services.selected_igdb_steam_player_feedback_research_report import (  # noqa: E501
    SelectedIgdbSteamPlayerFeedbackResearchReportError,
    SelectedIgdbSteamPlayerFeedbackResearchReportResult,
    SelectedIgdbSteamPlayerFeedbackResearchReportService,
)
from game_market_intel.services.selected_igdb_steam_research_report import (
    SelectedIgdbSteamResearchReportRequest,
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
from game_market_intel.sources.steam_store_html import project_steam_store_html
from game_market_intel.sources.steam_user_reviews import ReviewCancelProbe


class SelectedIgdbSteamPlayerFeedbackBrowserResearchReportService:
    """Consume one capability-isolated pairing and reuse the shared G10B core."""

    def __init__(
        self,
        igdb_source_service: IgdbGameProfileSourceService | IgdbGameProfileSource,
        coordinator: SteamBrowserHandoffCoordinator,
        report_service: SelectedIgdbSteamPlayerFeedbackResearchReportService,
        run_guard: threading.Lock,
        *,
        utc_clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._igdb_source_service = igdb_source_service
        self._coordinator = coordinator
        self._report_service = report_service
        self._run_guard = run_guard
        self._utc_clock = utc_clock

    async def run(
        self,
        submission: SteamBrowserSubmission,
        page_html: str,
        *,
        cancel_probe: ReviewCancelProbe | None = None,
    ) -> SelectedIgdbSteamPlayerFeedbackResearchReportResult:
        self._coordinator.validate_submission(submission)
        providers = self._report_service.preflight_providers()
        if not self._run_guard.acquire(blocking=False):
            raise SelectedIgdbSteamPlayerFeedbackResearchReportError(
                "research_report_busy",
                "Another selected IGDB and Steam report is active.",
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
                steam_projection = project_steam_store_html(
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
            request = SelectedIgdbSteamResearchReportRequest(
                igdb_id=submission.composite.igdb_id,
                selected_title=submission.composite.selected_title,
                steam_app_id=submission.composite.steam_app_id,
                steam_expected_title=submission.composite.steam_expected_title,
                research_object_revision=(
                    submission.composite.research_object_revision
                ),
            )
            return await self._report_service.run_from_validated_product_page(
                request,
                profile,
                steam_projection,
                providers,
                browser_handoff=True,
                cancel_probe=cancel_probe,
            )
        finally:
            self._run_guard.release()
