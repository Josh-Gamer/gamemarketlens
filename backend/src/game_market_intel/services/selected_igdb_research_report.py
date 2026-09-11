"""Application service for one selected IGDB game-profile automatic report."""

from __future__ import annotations

import threading
import unicodedata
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
from game_market_intel.llm.base import ProviderConfigurationError
from game_market_intel.research_reports.fact_budgets import (
    selected_igdb_profile_budget,
)
from game_market_intel.research_reports.ids import (
    content_sha256,
    create_research_object_id,
    create_source_id_from_components,
)
from game_market_intel.research_reports.models import (
    ResearchObject,
    ResearchObjectInput,
    ResearchReportResult,
    SourceRecord,
    ValidatedSourceMaterial,
)
from game_market_intel.research_reports.providers import (
    ResearchReportSynthesizer,
    StructuredFactExtractor,
)
from game_market_intel.research_reports.providers.factory import (
    create_openai_selected_profile_research_report_providers,
)
from game_market_intel.research_reports.providers.openai_provider import OpenAIClient
from game_market_intel.research_reports.source_projection import (
    ValidatedIgdbProjectedSourceMaterial,
    build_selected_igdb_segments,
)
from game_market_intel.services.research_report_execution import (
    InlineResearchReportExecutor,
    ResearchReportSyncExecutor,
)
from game_market_intel.services.research_reports import (
    ResearchReportPipelineError,
    run_research_report_from_validated_materials,
)
from game_market_intel.sources.igdb_game_profile import (
    IgdbGameProfileSourceService,
    ProjectedIgdbGameProfile,
)


class SelectedIgdbResearchReportRequest(BaseModel):
    """Strict browser-to-service binding; no source material crosses this boundary."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    igdb_id: int = Field(gt=0)
    selected_title: str
    research_object_revision: int = Field(gt=0)

    @field_validator("selected_title")
    @classmethod
    def validate_selected_title(cls, value: str) -> str:
        from game_market_intel.identity.models import normalize_bounded_text

        return normalize_bounded_text(
            value,
            minimum_scalars=1,
            maximum_scalars=180,
            maximum_bytes=720,
        )


class IgdbGameProfileSource(Protocol):
    async def acquire(self, igdb_id: int) -> ProjectedIgdbGameProfile: ...


class SelectedIgdbResearchSource(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    provider: Literal["igdb"] = "igdb"
    source_game_id: int = Field(gt=0)
    title: str = Field(min_length=1, max_length=180)


@dataclass(frozen=True)
class SelectedIgdbResearchReportResult:
    research_source: SelectedIgdbResearchSource
    report_result: ResearchReportResult


@dataclass(frozen=True)
class SelectedIgdbResearchReportError(Exception):
    category: Literal[
        "research_report_input", "identity_busy", "source_identity_mismatch"
    ]
    message: str
    status_code: int
    field: str | None = None


_URL_ADAPTER: TypeAdapter[AnyHttpUrl] = TypeAdapter(AnyHttpUrl)


ProviderFactory = Callable[
    [AppSettings], tuple[StructuredFactExtractor, ResearchReportSynthesizer]
]


def _normalized_title(value: str) -> str:
    return unicodedata.normalize("NFC", value).casefold()


def build_igdb_validated_material(
    profile: ProjectedIgdbGameProfile,
    *,
    revision: int,
    two_source: bool = False,
) -> tuple[ResearchObject, ValidatedIgdbProjectedSourceMaterial]:
    """Build the one public SourceRecord without a packet-only collection marker."""

    research_object_input = ResearchObjectInput(
        title=profile.title,
        canonical_source="IGDB",
        canonical_source_id=str(profile.source_game_id),
        canonical_url=_URL_ADAPTER.validate_python(profile.canonical_url),
        revision=revision,
    )
    research_object = ResearchObject(
        **research_object_input.model_dump(),
        research_object_id=create_research_object_id(research_object_input),
    )
    digest = content_sha256(profile.content_text)
    source_id = create_source_id_from_components(
        research_object,
        source_key="igdb-game-profile",
        canonical_url=profile.canonical_url,
        provider_source_id=str(profile.source_game_id),
        content_digest=digest,
    )
    source_record = SourceRecord(
        source_id=source_id,
        research_object_id=research_object.research_object_id,
        research_object_revision=research_object.revision,
        source_family="identity_official_metadata",
        source_type="igdb_game_profile",
        source_label=f"IGDB {profile.title}",
        canonical_url=research_object.canonical_url,
        provider_source_id=str(profile.source_game_id),
        retrieved_at=profile.retrieved_at,
        published_at=None,
        language=None,
        platform=None,
        region=None,
        time_scope="Current run-time IGDB game-profile snapshot",
        attribution="IGDB — third-party game database metadata",
        reuse_note=(
            (
                "Third-party IGDB game-database metadata; not an official developer "
                "or publisher statement. Deterministic facts use the typed bounded "
                "projection; optional extraction sees only bounded summary/storyline "
                "segments and may add at most two drafts. This source contributes "
                "identity and profile metadata to the limited IGDB plus Steam Store "
                "report and is not independent triangulation."
            )
            if two_source
            else (
                "Third-party IGDB game-database metadata; not an official developer "
                "or publisher statement. Deterministic facts use the typed bounded "
                "projection; optional extraction sees only bounded summary/storyline "
                "segments and may add at most three drafts. One-source game-profile "
                "scope only."
            )
        ),
        content_sha256=digest,
        safe_excerpt=profile.content_text[:500],
    )
    material = ValidatedSourceMaterial(
        source_record=source_record,
        content_text=profile.content_text,
    )
    return research_object, ValidatedIgdbProjectedSourceMaterial(
        material=material,
        structured_projection=profile.structured_projection,
        limitation_events=profile.limitation_events,
        unstructured_segments=build_selected_igdb_segments(
            source_record.source_id,
            profile.structured_projection,
            two_source=two_source,
        ),
    )


class SelectedIgdbResearchReportService:
    """Preflight provider config, acquire one source, then call the shared G1 core."""

    def __init__(
        self,
        source_service: IgdbGameProfileSourceService | IgdbGameProfileSource,
        settings: AppSettings,
        *,
        openai_client: OpenAIClient | None = None,
        provider_factory: ProviderFactory | None = None,
        executor: ResearchReportSyncExecutor | None = None,
    ) -> None:
        self._source_service = source_service
        self._settings = settings
        self._openai_client = openai_client
        self._provider_factory = provider_factory
        self._executor = (
            executor if executor is not None else InlineResearchReportExecutor()
        )
        self._active_guard = threading.Lock()

    def _providers(
        self,
    ) -> tuple[StructuredFactExtractor, ResearchReportSynthesizer]:
        try:
            if self._settings.research_report_provider != "openai":
                raise ProviderConfigurationError(
                    "Selected-game automatic reports require "
                    "GMI_RESEARCH_REPORT_PROVIDER=openai."
                )
            if self._settings.openai_api_key is None:
                raise ProviderConfigurationError(
                    "OPENAI_API_KEY is required for selected-game automatic reports."
                )
            if self._settings.research_report_openai_model is None:
                raise ProviderConfigurationError(
                    "GMI_RESEARCH_REPORT_OPENAI_MODEL is required for "
                    "selected-game automatic reports."
                )
            if self._provider_factory is not None:
                return self._provider_factory(self._settings)
            return create_openai_selected_profile_research_report_providers(
                self._settings,
                preset_id="selected_igdb_profile_v1",
                openai_client=self._openai_client,
            )
        except ProviderConfigurationError as exc:
            raise ResearchReportPipelineError(
                str(exc),
                kind="provider_configuration",
            ) from None
        except Exception:
            raise ResearchReportPipelineError(
                "The selected-game research-report provider configuration failed "
                "safely.",
                kind="provider_configuration",
            ) from None

    async def run(
        self,
        request: SelectedIgdbResearchReportRequest,
    ) -> SelectedIgdbResearchReportResult:
        if not self._active_guard.acquire(blocking=False):
            raise SelectedIgdbResearchReportError(
                "identity_busy",
                "Another selected-game automatic report is active. Wait for it to "
                "finish or cancel it.",
                409,
            )
        try:
            providers = self._providers()
            profile = await self._source_service.acquire(request.igdb_id)
            if _normalized_title(request.selected_title) != _normalized_title(
                profile.title
            ):
                raise SelectedIgdbResearchReportError(
                    "source_identity_mismatch",
                    "The selected game no longer matches the exact IGDB source. Search "
                    "and confirm the game again before generating a report.",
                    409,
                    "selected_title",
                )
            research_object, material = build_igdb_validated_material(
                profile,
                revision=request.research_object_revision,
            )
            result = await self._executor.run(
                lambda: run_research_report_from_validated_materials(
                    research_object,
                    (material,),
                    providers[0],
                    providers[1],
                    budget_plan=selected_igdb_profile_budget(),
                )
            )
            return SelectedIgdbResearchReportResult(
                research_source=SelectedIgdbResearchSource(
                    source_game_id=profile.source_game_id,
                    title=profile.title,
                ),
                report_result=result,
            )
        finally:
            self._active_guard.release()
