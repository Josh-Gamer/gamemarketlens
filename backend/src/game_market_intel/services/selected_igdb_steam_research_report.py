"""Atomic selected-IGDB plus confirmed-Steam limited report service."""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal, Protocol

from pydantic import (
    AnyHttpUrl,
    BaseModel,
    ConfigDict,
    Field,
    TypeAdapter,
    field_validator,
)

from game_market_intel.config import AppSettings
from game_market_intel.identity.models import normalize_bounded_text
from game_market_intel.llm.base import ProviderConfigurationError
from game_market_intel.research_reports.fact_budgets import (
    selected_igdb_steam_store_budget,
)
from game_market_intel.research_reports.models import ResearchReportResult
from game_market_intel.research_reports.providers import (
    ResearchReportSynthesizer,
    StructuredFactExtractor,
)
from game_market_intel.research_reports.providers.factory import (
    create_openai_selected_profile_research_report_providers,
)
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.steam_store_source_projection import (
    build_steam_store_validated_material,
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
from game_market_intel.services.steam_browser_handoff import (
    SteamBrowserHandoffCoordinator,
    SteamBrowserResearchComposite,
)
from game_market_intel.sources.igdb_game_profile import (
    IgdbGameProfileSourceService,
)
from game_market_intel.sources.steam_store_html import (
    TITLE_BYTES,
    TITLE_SCALARS,
    UINT32_MAX,
    SteamStoreProductPageProjectionV1,
)
from game_market_intel.sources.steam_store_product_page import (
    SteamStoreProductPageError,
    SteamStoreProductPageService,
)


class SelectedIgdbSteamResearchReportRequest(BaseModel):
    """Strict five-field composite binding; no source text or URL is accepted."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    igdb_id: int = Field(gt=0)
    selected_title: str
    steam_app_id: int = Field(gt=0, le=UINT32_MAX)
    steam_expected_title: str
    research_object_revision: int = Field(gt=0)

    @field_validator("selected_title", "steam_expected_title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        return normalize_bounded_text(
            value,
            minimum_scalars=1,
            maximum_scalars=TITLE_SCALARS,
            maximum_bytes=TITLE_BYTES,
        )


class SteamStoreResearchSource(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    provider: Literal["steam_store"] = "steam_store"
    steam_app_id: int = Field(gt=0, le=UINT32_MAX)
    title: str = Field(min_length=1, max_length=TITLE_SCALARS)
    canonical_url: AnyHttpUrl


class SelectedIgdbSteamResearchSources(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    igdb_game_profile: SelectedIgdbResearchSource
    steam_store_product_page: SteamStoreResearchSource


@dataclass(frozen=True)
class SelectedIgdbSteamResearchReportResult:
    research_sources: SelectedIgdbSteamResearchSources
    report_result: ResearchReportResult


@dataclass(frozen=True)
class SelectedIgdbSteamResearchReportError(Exception):
    category: Literal["research_report_input", "research_report_busy"]
    message: str
    status_code: int


class SteamStoreProductPageSource(Protocol):
    async def acquire(
        self, steam_app_id: int, expected_title: str
    ) -> SteamStoreProductPageProjectionV1: ...


_URL_ADAPTER: TypeAdapter[AnyHttpUrl] = TypeAdapter(AnyHttpUrl)


ProviderFactory = Callable[
    [AppSettings], tuple[StructuredFactExtractor, ResearchReportSynthesizer]
]


class SelectedIgdbSteamResearchReportService:
    """Preflight, acquire two ordered sources, and publish atomically or not at all."""

    def __init__(
        self,
        igdb_source_service: IgdbGameProfileSourceService | IgdbGameProfileSource,
        steam_source_service: (
            SteamStoreProductPageService | SteamStoreProductPageSource
        ),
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
        self._settings = settings
        self._openai_client = openai_client
        self._provider_factory = provider_factory
        self._executor = (
            executor if executor is not None else InlineResearchReportExecutor()
        )
        self._handoff_coordinator = (
            handoff_coordinator or SteamBrowserHandoffCoordinator()
        )
        self._active_guard = run_guard or threading.Lock()

    @property
    def handoff_coordinator(self) -> SteamBrowserHandoffCoordinator:
        return self._handoff_coordinator

    @property
    def run_guard(self) -> threading.Lock:
        return self._active_guard

    def preflight_providers(
        self,
    ) -> tuple[StructuredFactExtractor, ResearchReportSynthesizer]:
        return self._providers()

    def _providers(
        self,
    ) -> tuple[StructuredFactExtractor, ResearchReportSynthesizer]:
        try:
            if self._settings.research_report_provider != "openai":
                raise ProviderConfigurationError(
                    "Limited multi-source reports require "
                    "GMI_RESEARCH_REPORT_PROVIDER=openai."
                )
            if self._settings.openai_api_key is None:
                raise ProviderConfigurationError(
                    "OPENAI_API_KEY is required for limited multi-source reports."
                )
            if self._settings.research_report_openai_model is None:
                raise ProviderConfigurationError(
                    "GMI_RESEARCH_REPORT_OPENAI_MODEL is required for limited "
                    "multi-source reports."
                )
            if self._provider_factory is not None:
                return self._provider_factory(self._settings)
            return create_openai_selected_profile_research_report_providers(
                self._settings,
                preset_id="selected_igdb_steam_store_v1",
                openai_client=self._openai_client,
            )
        except ProviderConfigurationError as exc:
            raise ResearchReportPipelineError(
                str(exc), kind="provider_configuration"
            ) from None
        except Exception:
            raise ResearchReportPipelineError(
                "The limited multi-source report provider configuration failed safely.",
                kind="provider_configuration",
            ) from None

    async def run(
        self,
        request: SelectedIgdbSteamResearchReportRequest,
    ) -> SelectedIgdbSteamResearchReportResult:
        if not self._active_guard.acquire(blocking=False):
            raise SelectedIgdbSteamResearchReportError(
                "research_report_busy",
                "Another limited multi-source report is active.",
                409,
            )
        try:
            providers = self._providers()
            profile = await self._igdb_source_service.acquire(request.igdb_id)
            if request.selected_title != profile.title:
                raise SelectedIgdbSteamResearchReportError(
                    "research_report_input",
                    "The selected game no longer matches the exact IGDB source. "
                    "Search and confirm the game again before generating a report.",
                    409,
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
                            research_object_revision=(request.research_object_revision),
                        )
                    )
                raise
            if (
                steam_projection.steam_app_id != request.steam_app_id
                or steam_projection.validated_title != request.steam_expected_title
            ):
                raise SelectedIgdbSteamResearchReportError(
                    "research_report_input",
                    "The confirmed Steam Store binding no longer matches its source.",
                    409,
                )
            research_object, igdb_material = build_igdb_validated_material(
                profile,
                revision=request.research_object_revision,
                two_source=True,
            )
            steam_material = build_steam_store_validated_material(
                research_object,
                steam_projection,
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
            return SelectedIgdbSteamResearchReportResult(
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
                report_result=result,
            )
        finally:
            self._active_guard.release()
