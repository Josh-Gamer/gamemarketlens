"""Explicit direct-research dependencies over the app's existing report runtime."""

from __future__ import annotations

import asyncio
import copy
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from threading import Event
from types import TracebackType
from typing import Literal, cast
from uuid import UUID

from pydantic import SecretStr

from game_market_intel.api.bff_direct_research_models import (
    DirectFamily,
    DirectResult,
    JointInsufficientData,
    ResearchWarning,
    WarningCode,
    validate_capture_budgets,
    validate_direct_result,
)
from game_market_intel.api.bff_http_common import (
    BffWorkerExecutor,
    await_owned,
    await_worker,
)
from game_market_intel.api.bff_joint_identity import JointIdentityData
from game_market_intel.api.bff_joint_runtime import BffJointResearch
from game_market_intel.api.bff_native_binding_models import (
    NativeBindingRequest,
    NativeBindingReview,
)
from game_market_intel.api.bff_purchase_models import (
    PurchaseReview,
    PurchaseReviewRequest,
)
from game_market_intel.api.bff_report_history_runtime import BffReportHistoryRuntime
from game_market_intel.api.bff_research_admission import BffResearchAdmission
from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.api.bff_trial_models import TrialSearchData
from game_market_intel.api.bff_trial_runtime import BffTrialResearch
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
from game_market_intel.api.request_diagnostics import (
    diagnostic_capacity_read,
    diagnostic_provider_response,
)
from game_market_intel.api.wikidata_game_profile_report import (
    selected_wikidata_research_report_run_data,
)
from game_market_intel.config import AppSettings
from game_market_intel.identity.game_match_models import GameIdentityMatchResolveRequest
from game_market_intel.identity.game_matches import (
    GameIdentityMatchService,
    GameIdentityMatchServiceResult,
)
from game_market_intel.research_reports.controlled_research import (
    ControlledResearchAdmission,
    ControlledResearchExecution,
)
from game_market_intel.research_reports.cost_policy import ResearchCostUnavailable
from game_market_intel.research_reports.cost_provider import CostBoundOpenAIClient
from game_market_intel.research_reports.joint_access import (
    JointSteamAccessRequired,
    SteamAccessDecision,
)
from game_market_intel.research_reports.joint_selection import (
    NeutralTrialSelection,
    SelectedNeutralResearchRequest,
)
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
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.research_reports.trial_policy import TrialSelection
from game_market_intel.services.joint_steam_supplement import PreparedSteamSupplement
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
from game_market_intel.services.source_budgets import PREPARATION_SCOPE_SECONDS
from game_market_intel.services.steam_browser_handoff import (
    SteamBrowserHandoffCoordinator,
)
from game_market_intel.sources.itad_prices import ItadPriceSource
from game_market_intel.sources.itad_projection import ItadBinding
from game_market_intel.sources.opencritic_critic import (
    OpenCriticBinding,
    OpenCriticCriticSource,
)
from game_market_intel.sources.steam_user_reviews import SteamUserReviewsService
from game_market_intel.storage.postgresql.research_cost import (
    ResearchCostAdmission,
    ResearchCostOperation,
)

type DirectRequest = (
    SelectedIgdbResearchReportRequest
    | SelectedNeutralResearchRequest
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
    identity: GameIdentityMatchService | None
    _joint: BffJointResearch | None
    _trial: BffTrialResearch | None
    _cost_operation: ResearchCostOperation | None
    continuations: OwnedReportContinuationRegistry | None
    admission: BffResearchAdmission
    controlled_research: ControlledResearchAdmission | None
    _observation: BffResearchObservation | None
    _settings: AppSettings
    _igdb: IgdbGameProfileSource
    _itad_igdb: IgdbGameProfileSource | None
    _itad: ItadPriceSource | None
    _opencritic: OpenCriticCriticSource | None
    _opencritic_igdb: IgdbGameProfileSource | None
    _wikidata: WikidataGameProfileSource
    _steam: SteamStoreProductPageSource
    _reviews: SteamUserReviewsService
    _client: OpenAIClient | None
    _execution: ControlledResearchExecution | None
    _cost_admission: ResearchCostAdmission | None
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
            or (
                type(self.identity) is not GameIdentityMatchService
                and (
                    self.identity is not None
                    or (
                        type(self._joint) is not BffJointResearch
                        and type(self._trial) is not BffTrialResearch
                    )
                )
            )
            or type(self._executor) is not BffWorkerExecutor
        ):
            raise RuntimeError(_ERROR)
        self.history.require_available()

    async def aclose(self, *, clear_supplements: bool = True) -> None:
        # The external resource context owns source/provider clients, not this facade.
        if not self._closed:
            self.require_available()
            if (
                clear_supplements
                and self._cost_operation is None
                and self._joint is not None
                and self._joint.supplements is not None
            ):
                self._joint.supplements.clear()
            if clear_supplements and self._trial is not None:
                self._trial.supplements.clear()
            object.__setattr__(self, "_closed", True)

    async def search(
        self, owner: UUID, request: GameIdentityMatchResolveRequest
    ) -> GameIdentityMatchServiceResult | JointIdentityData | TrialSearchData:
        self.require_available()
        if self._trial is not None:
            return await self._trial.search(owner, request)
        if self._cost_admission is not None:
            await await_worker(partial(self._cost_admission.authorize_source, owner))
        if self.controlled_research is not None:
            self.controlled_research.search(
                owner,
                request.game_name,
                request.language,
                (request.platform, request.region, request.release_or_edition),
            )
        if self._joint is not None:
            return await self._joint.identity(owner)
        if self.identity is None:
            raise ResearchCostUnavailable()
        return await self.identity.resolve(request)

    async def prepare_trial(
        self,
        owner: UUID,
        request: (
            TrialSelection
            | NeutralTrialSelection
            | NativeBindingRequest
            | PurchaseReviewRequest
        ),
    ) -> JointIdentityData | NativeBindingReview | PurchaseReview:
        self.require_available()
        trial = self._trial
        if trial is None:
            raise ResearchCostUnavailable()
        operation = partial(self._prepare_trial_owned, owner, request)
        return await await_owned(
            operation
            if trial.source_gate.scheduled
            else lambda: trial.source_gate.identity(operation)
        )

    async def _prepare_trial_owned(
        self,
        owner: UUID,
        request: (
            TrialSelection
            | NeutralTrialSelection
            | NativeBindingRequest
            | PurchaseReviewRequest
        ),
    ) -> JointIdentityData | NativeBindingReview | PurchaseReview:
        assert self._trial is not None
        # One deadline for the original preparation, including every subsequent
        # provider/edition step. Disconnects drain this same owned operation.
        source_deadline = (
            asyncio.get_running_loop().time() + PREPARATION_SCOPE_SECONDS
            if self._trial.source_gate.scheduled
            else None
        )
        if isinstance(request, NativeBindingRequest):
            from game_market_intel.api.bff_native_binding import review_native_binding

            return await review_native_binding(
                self._trial, owner, request, source_deadline=source_deadline
            )
        if isinstance(request, PurchaseReviewRequest):
            from game_market_intel.api.bff_purchase_review import review_purchase

            return await review_purchase(
                self._trial, owner, request, source_deadline=source_deadline
            )
        prepare = (
            partial(self._trial.prepare, source_deadline=source_deadline)
            if source_deadline is not None
            else self._trial.prepare
        )
        return await prepare(owner, request)

    def paid(
        self,
        owner: UUID | None,
        execution: ControlledResearchExecution | None = None,
    ) -> _PaidResearchExecution:
        return _PaidResearchExecution(self, owner, execution)

    async def generate(
        self,
        family: DirectFamily,
        request: DirectRequest,
        *,
        owner: UUID | None = None,
        handoff_coordinator: SteamBrowserHandoffCoordinator | None = None,
        expected_itad_binding: ItadBinding | None = None,
        expected_opencritic_binding: OpenCriticBinding | None = None,
        available_sources: bool = False,
        steam_supplement: PreparedSteamSupplement | None = None,
        steam_access_decision: SteamAccessDecision | None = None,
        report_language: ReportLanguage | None = None,
    ) -> PreparedDirectReport | JointInsufficientData | JointSteamAccessRequired:
        self.require_available()
        if report_language is not None and (
            family != "joint_game_evidence"
            or (
                self._trial is not None
                and self._trial.configuration.version != "private-research-v2"
            )
            or (
                self._trial is None
                and (
                    self._joint is None
                    or self._joint.configuration.trial_window is None
                    or not self._joint.configuration.trial_window.private_access
                )
            )
        ):
            raise ResearchCostUnavailable()
        if steam_access_decision is not None and (
            family != "joint_game_evidence" or steam_supplement is not None
        ):
            raise ResearchCostUnavailable()
        if self._trial is not None:
            if (
                owner is None
                or family != "joint_game_evidence"
                or not isinstance(
                    request,
                    (SelectedIgdbResearchReportRequest, SelectedNeutralResearchRequest),
                )
                or handoff_coordinator is not None
                or (
                    (steam_supplement is not None or steam_access_decision is not None)
                    and self._trial.configuration.version != "private-research-v2"
                )
                or expected_itad_binding is not None
                or expected_opencritic_binding is not None
            ):
                raise ResearchCostUnavailable()
            return await self._trial.generate(
                owner,
                request,
                steam_supplement,
                steam_access_decision=steam_access_decision,
                report_language=report_language,
            )
        if steam_supplement is not None and family != "joint_game_evidence":
            raise ResearchCostUnavailable()
        if family == "joint_game_evidence" and (
            self._joint is None
            or self.controlled_research is None
            or self.controlled_research.config.mode != "joint_selected"
            or handoff_coordinator is not None
        ):
            raise ResearchCostUnavailable()
        if family == "igdb_opencritic_critic_evidence":
            gate = self.controlled_research
            critic = None if gate is None else gate.config.opencritic
            if (
                gate is None
                or gate.config.mode != "opencritic_selected"
                or critic is None
                or self._opencritic is None
                or self._opencritic_igdb is None
                or self._cost_admission is None
                or (
                    expected_opencritic_binding is not None
                    and expected_opencritic_binding != critic.binding
                )
            ):
                raise ResearchCostUnavailable()
        elif expected_opencritic_binding is not None:
            raise ResearchCostUnavailable()
        if family == "igdb_itad_price_snapshot" and (
            (not available_sources and (self._itad is None or self._itad_igdb is None))
            or (available_sources and expected_itad_binding is not None)
            or self.controlled_research is None
            or self.controlled_research.config.mode != "itad_price_selected"
        ):
            raise ResearchCostUnavailable()
        execution = None
        gate = self.controlled_research
        if gate is not None:
            if owner is None:
                raise ResearchCostUnavailable()
            if handoff_coordinator is not None and (
                family not in ("steam", "feedback")
                or f"{family}_browser" not in gate.config.families
                or self.continuations is None
                or not self.continuations.owns_handoff(handoff_coordinator)
            ):
                raise ResearchCostUnavailable()
            execution = gate.select(owner, family, request)
        if family == "joint_game_evidence":
            assert self._joint is not None and owner is not None
            self._joint.service.require_session_budget(owner)
        async with self.paid(owner, execution) as bounded:
            # A reserve may have waited/committed as the fixed window expired.
            # Close can release undispatched reservations even after this denial.
            if gate is not None:
                assert owner is not None
                gate.check(execution, owner)
            if owner is not None and self._cost_admission is not None:
                await await_worker(
                    partial(self._cost_admission.authorize_source, owner)
                )
            return await bounded._generate(
                family,
                request,
                handoff_coordinator=handoff_coordinator,
                expected_itad_binding=expected_itad_binding,
                available_sources=available_sources,
                steam_supplement=steam_supplement,
                steam_access_decision=steam_access_decision,
                report_language=report_language,
            )

    async def _generate(
        self,
        family: DirectFamily,
        request: DirectRequest,
        *,
        handoff_coordinator: SteamBrowserHandoffCoordinator | None = None,
        expected_itad_binding: ItadBinding | None = None,
        available_sources: bool = False,
        steam_supplement: PreparedSteamSupplement | None = None,
        steam_access_decision: SteamAccessDecision | None = None,
        report_language: ReportLanguage | None = None,
    ) -> PreparedDirectReport | JointInsufficientData | JointSteamAccessRequired:
        self.require_available()
        if (steam_supplement is not None or steam_access_decision is not None) and (
            family != "joint_game_evidence"
        ):
            raise ResearchCostUnavailable()
        if self.controlled_research is not None:
            if handoff_coordinator is not None and (
                family not in ("steam", "feedback")
                or f"{family}_browser" not in self.controlled_research.config.families
                or self.continuations is None
                or not self.continuations.owns_handoff(handoff_coordinator)
            ):
                raise ResearchCostUnavailable()
            self.controlled_research.check_selection(self._execution, family, request)
        if family == "joint_game_evidence":
            if (
                self._joint is None
                or self._cost_operation is None
                or self._client is None
                or self._settings.research_report_openai_model is None
            ):
                raise ResearchCostUnavailable()
            return await self._joint.prepare(
                self._cost_operation,
                self._client,
                self._settings.research_report_openai_model,
                supplement=steam_supplement,
                steam_access_decision=steam_access_decision,
                report_language=report_language,
            )
        warnings: tuple[ResearchWarning, ...] = ()
        descriptor: AutomaticReportRegenerationDescriptor
        settings = copy.deepcopy(self._settings)
        if (
            family == "igdb_opencritic_critic_evidence"
            and type(request) is SelectedIgdbResearchReportRequest
        ):
            from game_market_intel.api.bff_opencritic_runtime import run_opencritic

            data, descriptor = await run_opencritic(self, request, settings)
        elif (
            family == "igdb_itad_price_snapshot"
            and type(request) is SelectedIgdbResearchReportRequest
        ):
            from game_market_intel.api.igdb_itad_price_report import itad_run_data
            from game_market_intel.services.available_itad_report import (
                PARTIAL_PRICE_MESSAGES,
                run_available_itad,
                with_price_limitation,
            )
            from game_market_intel.services.selected_igdb_itad_report import (
                SelectedIgdbItadReportService,
                SelectedIgdbItadResult,
            )
            from game_market_intel.services.selected_igdb_research_report import (
                SelectedIgdbResearchReportResult,
            )

            if (
                self.controlled_research is None
                or self.controlled_research.config.steam_app_id is None
            ):
                raise ResearchCostUnavailable()
            price_message = None
            available_result: SelectedIgdbItadResult | SelectedIgdbResearchReportResult
            if self._itad is None or self._itad_igdb is None:
                if not available_sources:
                    raise ResearchCostUnavailable()
                price_message = PARTIAL_PRICE_MESSAGES["itad_not_configured"]
                available_result = with_price_limitation(
                    await SelectedIgdbResearchReportService(
                        self._igdb,
                        settings,
                        openai_client=self._client,
                        executor=self._executor,
                    ).run(request),
                    price_message,
                )
            else:
                itad_service = SelectedIgdbItadReportService(
                    self._itad_igdb,
                    self._itad,
                    settings,
                    steam_app_id=self.controlled_research.config.steam_app_id,
                    openai_client=self._client,
                    executor=self._executor,
                )
                if available_sources:
                    available_result, price_message = await run_available_itad(
                        itad_service, request
                    )
                else:
                    available_result = await itad_service.run(
                        request, expected_binding=expected_itad_binding
                    )
            if isinstance(available_result, SelectedIgdbItadResult):
                data, descriptor = itad_run_data(request, available_result)
            else:
                data = selected_igdb_research_report_run_data(request, available_result)
                descriptor = build_igdb_game_profile_descriptor(request)
                family = "igdb"
                assert price_message is not None
                warnings = (
                    ResearchWarning(code="partial_price_source", message=price_message),
                )
        elif family == "igdb" and type(request) is SelectedIgdbResearchReportRequest:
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


class _PaidResearchExecution:
    """Close only after the original source/worker execution has settled."""

    def __init__(
        self,
        runtime: BffDirectResearchRuntime,
        owner: UUID | None,
        execution: ControlledResearchExecution | None,
    ) -> None:
        self.runtime, self.owner = runtime, owner
        self.execution = execution
        self.admission = runtime._cost_admission
        self.operation: ResearchCostOperation | None = None
        self.client: CostBoundOpenAIClient | None = None

    async def __aenter__(self) -> BffDirectResearchRuntime:
        runtime = self.runtime
        runtime.require_available()
        admission = runtime._cost_admission
        model = runtime._settings.research_report_openai_model
        if (
            admission is None
            or self.owner is None
            or model is None
            or runtime._client is None
            or any(
                factory is not None
                for factory in (
                    runtime._igdb_providers,
                    runtime._wikidata_providers,
                    runtime._combined_providers,
                    runtime._steam_providers,
                    runtime._feedback_providers,
                )
            )
        ):
            raise ResearchCostUnavailable()
        if runtime.controlled_research is not None:
            runtime.controlled_research.check(self.execution, self.owner)
            assert self.execution is not None
            admission = admission.for_execution(self.execution)
            self.admission = admission

        # This read closes before reserve/source/model work. It is not a slot
        # reservation: publication performs the final owner-locked capacity check.
        with diagnostic_capacity_read():
            await await_worker(
                partial(runtime.history.reports.require_capacity, self.owner)
            )
        if runtime.controlled_research is not None:
            runtime.controlled_research.consume_source_attempt(self.owner)

        # Stop a queued reservation on disconnect, but drain a racing commit and
        # retain its receipt so cleanup releases only the undispatched reservation.
        cancelled = Event()

        def reserve() -> None:
            assert self.owner is not None
            self.operation = admission.reserve(
                self.owner, model, cancelled=cancelled.is_set
            )

        try:
            await await_worker(reserve, on_cancel=cancelled.set)
            assert self.operation is not None
            client = CostBoundOpenAIClient(
                runtime._client,
                admission,
                self.operation,
                on_response=diagnostic_provider_response,
                on_settlement=(
                    runtime._observation.settled
                    if runtime._observation is not None
                    else None
                ),
            )
            self.client = client
            bounded = copy.copy(runtime)
            object.__setattr__(bounded, "_client", client)
            object.__setattr__(bounded, "_execution", self.execution)
            object.__setattr__(bounded, "_cost_operation", self.operation)
            return bounded
        except BaseException:
            await self._close()
            raise

    async def _close(self) -> None:
        operation = self.operation
        if operation is not None:
            admission = self.admission
            assert admission is not None
            await await_owned(
                lambda: await_worker(partial(admission.close, operation)),
                check_cancelled=False,
            )

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> Literal[False]:
        await self._close()
        if (
            exc_value is not None
            and self.client is not None
            and self.client.failure is not None
        ):
            raise self.client.failure from None
        return False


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
    cost_admission: ResearchCostAdmission | None = None,
    itad_source_service: ItadPriceSource | None = None,
    itad_igdb_source_service: IgdbGameProfileSource | None = None,
    opencritic_source_service: OpenCriticCriticSource | None = None,
    opencritic_igdb_source_service: IgdbGameProfileSource | None = None,
    controlled_research: ControlledResearchAdmission | None = None,
    observation: BffResearchObservation | None = None,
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
        ("_joint", None),
        ("_trial", None),
        ("_cost_operation", None),
        ("continuations", None),
        (
            "admission",
            BffResearchAdmission(
                monotonic_clock,
                scheduled=cost_admission.scheduled if cost_admission else False,
            ),
        ),
        ("controlled_research", controlled_research),
        ("_observation", observation),
        ("_settings", snapshot),
        ("_igdb", igdb_source_service),
        ("_itad", itad_source_service),
        ("_itad_igdb", itad_igdb_source_service),
        ("_opencritic", opencritic_source_service),
        ("_opencritic_igdb", opencritic_igdb_source_service),
        ("_wikidata", wikidata_source_service),
        ("_steam", steam_source_service),
        ("_reviews", review_source_service),
        ("_client", openai_client),
        ("_execution", None),
        ("_cost_admission", cost_admission),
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
