"""Explicit direct-research dependencies over the app's existing report runtime."""

from __future__ import annotations

import asyncio
import copy
from collections.abc import Callable
from dataclasses import dataclass
from typing import cast

from pydantic import SecretStr

from game_market_intel.api.bff_direct_research_models import (
    DirectFamily,
    DirectResult,
    ResearchWarning,
    WarningCode,
    validate_capture_budgets,
    validate_direct_result,
)
from game_market_intel.api.bff_http_common import BffWorkerExecutor
from game_market_intel.api.bff_report_history_runtime import BffReportHistoryRuntime
from game_market_intel.api.bff_research_admission import BffResearchAdmission
from game_market_intel.api.igdb_game_profile_report import (
    selected_igdb_research_report_run_data,
)
from game_market_intel.api.igdb_steam_player_feedback_report import (
    player_feedback_current_response_warnings,
    selected_igdb_steam_player_feedback_run_data,
)
from game_market_intel.api.igdb_steam_store_report import (
    selected_igdb_steam_research_report_run_data,
)
from game_market_intel.api.igdb_wikidata_game_profile_report import (
    selected_igdb_wikidata_research_report_run_data,
)
from game_market_intel.api.report_history import automatic_report_history_save_request
from game_market_intel.api.wikidata_game_profile_report import (
    selected_wikidata_research_report_run_data,
)
from game_market_intel.config import AppSettings
from game_market_intel.identity.game_matches import GameIdentityMatchService
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.published_results import (
    AutomaticReportHistorySaveRequest,
)
from game_market_intel.research_reports.regeneration_descriptors import (
    AutomaticReportRegenerationDescriptor,
)
from game_market_intel.research_reports.report_history_validation import (
    prepare_automatic_report_publication,
)
from game_market_intel.services.owned_report_continuations import (
    OwnedReportContinuationRegistry,
)
from game_market_intel.services.report_regeneration_descriptors import (
    build_igdb_game_profile_descriptor,
    build_igdb_steam_player_feedback_descriptor,
    build_igdb_steam_store_descriptor,
    build_igdb_wikidata_game_profile_descriptor,
    build_wikidata_game_profile_descriptor,
)
from game_market_intel.services.selected_igdb_research_report import (
    IgdbGameProfileSource,
    ProviderFactory,
    SelectedIgdbResearchReportRequest,
    SelectedIgdbResearchReportService,
)
from game_market_intel.services.selected_igdb_steam_player_feedback_research_report import (  # noqa: E501
    SelectedIgdbSteamPlayerFeedbackResearchReportService,
)
from game_market_intel.services.selected_igdb_steam_research_report import (
    SelectedIgdbSteamResearchReportRequest,
    SelectedIgdbSteamResearchReportService,
    SteamStoreProductPageSource,
)
from game_market_intel.services.selected_igdb_wikidata_research_report import (
    SelectedIgdbWikidataResearchReportRequest,
    SelectedIgdbWikidataResearchReportService,
)
from game_market_intel.services.selected_wikidata_research_report import (
    SelectedWikidataResearchReportRequest,
    SelectedWikidataResearchReportService,
    WikidataGameProfileSource,
)
from game_market_intel.services.steam_browser_handoff import (
    SteamBrowserHandoffCoordinator,
)
from game_market_intel.sources.steam_user_reviews import SteamUserReviewsService

type DirectRequest = (
    SelectedIgdbResearchReportRequest
    | SelectedWikidataResearchReportRequest
    | SelectedIgdbWikidataResearchReportRequest
    | SelectedIgdbSteamResearchReportRequest
)
_ERROR = "BFF direct research runtime is unavailable."


@dataclass(frozen=True, slots=True, repr=False)
class PreparedDirectReport:
    result: DirectResult
    save_request: AutomaticReportHistorySaveRequest
    warnings: tuple[ResearchWarning, ...]

    def __repr__(self) -> str:
        return "PreparedDirectReport()"


@dataclass(frozen=True, slots=True, init=False, repr=False)
class BffDirectResearchRuntime:
    history: BffReportHistoryRuntime
    identity: GameIdentityMatchService
    continuations: OwnedReportContinuationRegistry | None
    admission: BffResearchAdmission
    _settings: AppSettings
    _igdb: IgdbGameProfileSource
    _wikidata: WikidataGameProfileSource
    _steam: SteamStoreProductPageSource
    _reviews: SteamUserReviewsService
    _client: OpenAIClient | None
    _igdb_providers: ProviderFactory | None
    _wikidata_providers: ProviderFactory | None
    _combined_providers: ProviderFactory | None
    _steam_providers: ProviderFactory | None
    _feedback_providers: ProviderFactory | None
    _executor: BffWorkerExecutor
    _loop: asyncio.AbstractEventLoop
    _closed: bool

    def __init__(self) -> None:
        raise ValueError("Use the explicit direct research runtime builder.")

    def __repr__(self) -> str:
        return "BffDirectResearchRuntime()"

    def require_available(self) -> None:
        if (
            self._closed
            or asyncio.get_running_loop() is not self._loop
            or type(self.history) is not BffReportHistoryRuntime
            or type(self.identity) is not GameIdentityMatchService
            or type(self._executor) is not BffWorkerExecutor
        ):
            raise RuntimeError(_ERROR)
        self.history.require_available()

    async def aclose(self) -> None:
        # The external resource context owns source/provider clients, not this facade.
        if not self._closed:
            self.require_available()
            object.__setattr__(self, "_closed", True)

    async def generate(
        self,
        family: DirectFamily,
        request: DirectRequest,
        *,
        handoff_coordinator: SteamBrowserHandoffCoordinator | None = None,
    ) -> PreparedDirectReport:
        self.require_available()
        warnings: tuple[ResearchWarning, ...] = ()
        descriptor: AutomaticReportRegenerationDescriptor
        settings = copy.deepcopy(self._settings)
        if family == "igdb" and type(request) is SelectedIgdbResearchReportRequest:
            igdb = SelectedIgdbResearchReportService(
                self._igdb,
                settings,
                openai_client=self._client,
                provider_factory=self._igdb_providers,
                executor=self._executor,
            )
            igdb_result = await igdb.run(request)
            data = selected_igdb_research_report_run_data(request, igdb_result)
            descriptor = build_igdb_game_profile_descriptor(request)
        elif (
            family == "wikidata"
            and type(request) is SelectedWikidataResearchReportRequest
        ):
            wikidata = SelectedWikidataResearchReportService(
                self._wikidata,
                settings,
                openai_client=self._client,
                provider_factory=self._wikidata_providers,
                executor=self._executor,
            )
            wikidata_result = await wikidata.run(request)
            data = selected_wikidata_research_report_run_data(request, wikidata_result)
            descriptor = build_wikidata_game_profile_descriptor(request)
        elif (
            family == "combined"
            and type(request) is SelectedIgdbWikidataResearchReportRequest
        ):
            combined = SelectedIgdbWikidataResearchReportService(
                self._igdb,
                self._wikidata,
                settings,
                openai_client=self._client,
                provider_factory=self._combined_providers,
                executor=self._executor,
            )
            combined_result = await combined.run(request)
            data = selected_igdb_wikidata_research_report_run_data(
                request, combined_result
            )
            descriptor = build_igdb_wikidata_game_profile_descriptor(request)
            warnings = tuple(
                ResearchWarning(
                    code=code,
                    message=(
                        "The fresh cross-source relation could not be revalidated; "
                        "source-local report coverage remains explicit."
                    ),
                )
                for code in combined_result.warnings
            )
        elif (
            family == "steam"
            and type(request) is SelectedIgdbSteamResearchReportRequest
        ):
            steam = SelectedIgdbSteamResearchReportService(
                self._igdb,
                self._steam,
                settings,
                openai_client=self._client,
                provider_factory=self._steam_providers,
                executor=self._executor,
                handoff_coordinator=handoff_coordinator
                or SteamBrowserHandoffCoordinator(),
            )
            steam_result = await steam.run(request)
            data = selected_igdb_steam_research_report_run_data(request, steam_result)
            descriptor = build_igdb_steam_store_descriptor(request)
        elif (
            family == "feedback"
            and type(request) is SelectedIgdbSteamResearchReportRequest
        ):
            feedback = SelectedIgdbSteamPlayerFeedbackResearchReportService(
                self._igdb,
                self._steam,
                self._reviews,
                settings,
                openai_client=self._client,
                provider_factory=self._feedback_providers,
                executor=self._executor,
                handoff_coordinator=handoff_coordinator
                or SteamBrowserHandoffCoordinator(),
            )
            feedback_result = await feedback.run(request)
            data = selected_igdb_steam_player_feedback_run_data(
                request, feedback_result
            )
            descriptor = build_igdb_steam_player_feedback_descriptor(request)
            warnings = tuple(
                ResearchWarning(code=cast(WarningCode, code), message=message)
                for code, message in player_feedback_current_response_warnings(
                    feedback_result
                )
            )
        else:
            raise ValueError(_ERROR)
        await asyncio.sleep(0)
        public = validate_direct_result(data, family)
        save_request = automatic_report_history_save_request(data, descriptor)
        # This trust boundary enforces canonical artifact/PG projection limits
        # before completion authorization; G17AJ independently revalidates at write.
        prepare_automatic_report_publication(save_request)
        validate_capture_budgets(public, warnings)
        return PreparedDirectReport(public, save_request, warnings)


def build_direct_research_runtime(
    history: BffReportHistoryRuntime,
    *,
    settings: AppSettings,
    identity_service: GameIdentityMatchService,
    igdb_source_service: IgdbGameProfileSource,
    wikidata_source_service: WikidataGameProfileSource,
    steam_source_service: SteamStoreProductPageSource,
    review_source_service: SteamUserReviewsService,
    monotonic_clock: Callable[[], float],
    openai_client: OpenAIClient | None = None,
    igdb_provider_factory: ProviderFactory | None = None,
    wikidata_provider_factory: ProviderFactory | None = None,
    combined_provider_factory: ProviderFactory | None = None,
    steam_provider_factory: ProviderFactory | None = None,
    feedback_provider_factory: ProviderFactory | None = None,
) -> BffDirectResearchRuntime:
    if (
        type(history) is not BffReportHistoryRuntime
        or type(settings) is not AppSettings
    ):
        raise ValueError(_ERROR)
    history.require_available()
    snapshot = copy.deepcopy(settings)
    if (
        type(identity_service) is not GameIdentityMatchService
        or snapshot.research_report_provider != "openai"
        or type(snapshot.openai_api_key) is not SecretStr
        or not snapshot.openai_api_key.get_secret_value().strip()
        or type(snapshot.research_report_openai_model) is not str
        or not snapshot.research_report_openai_model.strip()
        or not all(
            callable(getattr(source, method, None))
            for source, method in (
                (igdb_source_service, "acquire"),
                (wikidata_source_service, "acquire"),
                (steam_source_service, "acquire"),
                (review_source_service, "collect"),
            )
        )
        or not callable(monotonic_clock)
    ):
        raise ValueError(_ERROR)
    factories = (
        igdb_provider_factory,
        wikidata_provider_factory,
        combined_provider_factory,
        steam_provider_factory,
        feedback_provider_factory,
    )
    if any(factory is not None and not callable(factory) for factory in factories):
        raise ValueError(_ERROR)
    if any(factory is None for factory in factories) and (
        openai_client is None
        or not callable(
            getattr(getattr(openai_client, "responses", None), "parse", None)
        )
    ):
        raise ValueError(_ERROR)
    runtime = object.__new__(BffDirectResearchRuntime)
    for name, value in (
        ("history", history),
        ("identity", identity_service),
        ("continuations", None),
        ("admission", BffResearchAdmission(monotonic_clock)),
        ("_settings", snapshot),
        ("_igdb", igdb_source_service),
        ("_wikidata", wikidata_source_service),
        ("_steam", steam_source_service),
        ("_reviews", review_source_service),
        ("_client", openai_client),
        ("_igdb_providers", igdb_provider_factory),
        ("_wikidata_providers", wikidata_provider_factory),
        ("_combined_providers", combined_provider_factory),
        ("_steam_providers", steam_provider_factory),
        ("_feedback_providers", feedback_provider_factory),
        ("_executor", BffWorkerExecutor()),
        ("_loop", asyncio.get_running_loop()),
        ("_closed", False),
    ):
        object.__setattr__(runtime, name, value)
    runtime.require_available()
    return runtime
