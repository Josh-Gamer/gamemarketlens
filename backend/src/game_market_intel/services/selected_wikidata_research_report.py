"""Application service for one selected exact-QID Wikidata profile report."""

from __future__ import annotations

import re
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
from game_market_intel.identity.models import (
    normalize_bounded_text,
    validate_canonical_language_tag,
)
from game_market_intel.llm.base import ProviderConfigurationError
from game_market_intel.research_reports.fact_budgets import (
    selected_wikidata_profile_budget,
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
    ValidatedWikidataProjectedSourceMaterial,
    build_selected_wikidata_segments,
)
from game_market_intel.services.research_report_execution import (
    InlineResearchReportExecutor,
    ResearchReportSyncExecutor,
)
from game_market_intel.services.research_reports import (
    ResearchReportPipelineError,
    run_research_report_from_validated_materials,
)
from game_market_intel.sources.wikidata_game_profile import (
    WIKIDATA_GAME_PROFILE_CONTENT_BYTES,
    ProjectedWikidataGameProfile,
    WikidataGameProfileSourceService,
)

_QID = re.compile(r"^Q[1-9][0-9]*$")
_MATCH_ID = re.compile(r"^gim-[0-9a-f]{12}$")
_AGGREGATION_REVISION = re.compile(r"^agr-[0-9a-f]{12}$")
_URL_ADAPTER: TypeAdapter[AnyHttpUrl] = TypeAdapter(AnyHttpUrl)


class SelectedWikidataResearchReportRequest(BaseModel):
    """Strict selected-match binding; no source material crosses the API."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    wikidata_qid: str
    selected_title: str
    selected_match_id: str
    aggregation_revision: str
    selection_revision: int = Field(gt=0)
    requested_language: str

    @field_validator("wikidata_qid")
    @classmethod
    def validate_qid(cls, value: str) -> str:
        if _QID.fullmatch(value) is None:
            raise ValueError("invalid Wikidata QID")
        return value

    @field_validator("selected_match_id")
    @classmethod
    def validate_match_id(cls, value: str) -> str:
        if _MATCH_ID.fullmatch(value) is None:
            raise ValueError("invalid selected match ID")
        return value

    @field_validator("aggregation_revision")
    @classmethod
    def validate_aggregation_revision(cls, value: str) -> str:
        if _AGGREGATION_REVISION.fullmatch(value) is None:
            raise ValueError("invalid aggregation revision")
        return value

    @field_validator("selected_title")
    @classmethod
    def validate_selected_title(cls, value: str) -> str:
        return normalize_bounded_text(
            value,
            minimum_scalars=1,
            maximum_scalars=180,
            maximum_bytes=720,
        )

    @field_validator("requested_language")
    @classmethod
    def validate_requested_language(cls, value: str) -> str:
        return validate_canonical_language_tag(value)


class WikidataGameProfileSource(Protocol):
    async def acquire(
        self, qid: str, requested_language: str
    ) -> ProjectedWikidataGameProfile: ...


class SelectedWikidataResearchSource(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    provider: Literal["wikidata"] = "wikidata"
    wikidata_qid: str
    title: str
    selected_match_id: str
    aggregation_revision: str
    selection_revision: int


@dataclass(frozen=True)
class SelectedWikidataResearchReportResult:
    research_source: SelectedWikidataResearchSource
    report_result: ResearchReportResult


@dataclass(frozen=True)
class SelectedWikidataResearchReportError(Exception):
    category: Literal["identity_busy", "source_identity_mismatch"]
    message: str
    status_code: int
    field: str | None = None


ProviderFactory = Callable[
    [AppSettings], tuple[StructuredFactExtractor, ResearchReportSynthesizer]
]


def _normalized_match_text(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).casefold().strip().split())


class _JointWikidataSourceMaterial(ValidatedSourceMaterial):
    """Internal joint projection; never widens legacy or request-input limits."""

    content_text: str = Field(
        min_length=1, max_length=WIKIDATA_GAME_PROFILE_CONTENT_BYTES
    )

    @field_validator("content_text")
    @classmethod
    def bounded_bytes(cls, value: str) -> str:
        if len(value.encode("utf-8")) > WIKIDATA_GAME_PROFILE_CONTENT_BYTES:
            raise ValueError("Joint Wikidata content exceeds its byte bound.")
        return value


def build_wikidata_validated_material(
    profile: ProjectedWikidataGameProfile,
    *,
    revision: int,
    joint_context: bool = False,
) -> tuple[ResearchObject, ValidatedWikidataProjectedSourceMaterial]:
    research_object_input = ResearchObjectInput(
        title=profile.title,
        canonical_source="Wikidata",
        canonical_source_id=profile.qid,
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
        source_key="wikidata-game-profile",
        canonical_url=profile.canonical_url,
        provider_source_id=profile.qid,
        content_digest=digest,
    )
    source_record = SourceRecord(
        source_id=source_id,
        research_object_id=research_object.research_object_id,
        research_object_revision=research_object.revision,
        source_family="identity_official_metadata",
        source_type="wikidata_game_profile",
        source_label=f"Wikidata {profile.title}",
        canonical_url=research_object.canonical_url,
        provider_source_id=profile.qid,
        retrieved_at=profile.retrieved_at,
        published_at=None,
        language=profile.title_language,
        platform=None,
        region=None,
        time_scope=(
            "Current run-time exact-QID Wikidata entity and bounded linked-label "
            "snapshot"
        ),
        attribution="Wikidata — community-maintained structured data (CC0)",
        reuse_note=(
            "Community-maintained Wikidata structured data under CC0; not an "
            "official developer or publisher statement. Deterministic facts use "
            "only the bounded typed exact-QID projection; linked QIDs and entity "
            "URLs remain exact, while at most one same-source batch may add "
            "requested-language or English labels. Optional extraction sees only "
            "the bounded description and may add at most one source-summary fact. "
            "One-source profile scope only."
        ),
        content_sha256=digest,
        safe_excerpt=profile.content_text[:500],
    )
    material_type = (
        _JointWikidataSourceMaterial
        if joint_context
        and profile.structured_projection.statement_contexts is not None
        else ValidatedSourceMaterial
    )
    material = material_type(
        source_record=source_record,
        content_text=profile.content_text,
    )
    return research_object, ValidatedWikidataProjectedSourceMaterial(
        material=material,
        structured_projection=profile.structured_projection,
        limitation_events=profile.limitation_events,
        unstructured_segments=build_selected_wikidata_segments(
            source_record.source_id,
            profile.structured_projection,
        ),
    )


class SelectedWikidataResearchReportService:
    """Preflight OpenAI, acquire one exact QID, and run the shared core."""

    def __init__(
        self,
        source_service: WikidataGameProfileSourceService | WikidataGameProfileSource,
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
                    "GMI_RESEARCH_REPORT_OPENAI_MODEL is required for selected-game "
                    "automatic reports."
                )
            if self._provider_factory is not None:
                return self._provider_factory(self._settings)
            return create_openai_selected_profile_research_report_providers(
                self._settings,
                preset_id="selected_wikidata_profile_v1",
                openai_client=self._openai_client,
            )
        except ProviderConfigurationError as exc:
            raise ResearchReportPipelineError(
                str(exc), kind="provider_configuration"
            ) from None
        except Exception:
            raise ResearchReportPipelineError(
                "The selected-game research-report provider configuration failed "
                "safely.",
                kind="provider_configuration",
            ) from None

    async def run(
        self, request: SelectedWikidataResearchReportRequest
    ) -> SelectedWikidataResearchReportResult:
        if not self._active_guard.acquire(blocking=False):
            raise SelectedWikidataResearchReportError(
                "identity_busy",
                "Another selected-game automatic report is active. Wait for it to "
                "finish or cancel it.",
                409,
            )
        try:
            providers = self._providers()
            profile = await self._source_service.acquire(
                request.wikidata_qid, request.requested_language
            )
            selected_key = _normalized_match_text(request.selected_title)
            if selected_key not in {
                _normalized_match_text(candidate)
                for candidate in profile.title_candidates
            }:
                raise SelectedWikidataResearchReportError(
                    "source_identity_mismatch",
                    "The selected game no longer matches the exact Wikidata entity. "
                    "Resolve and select the game again before generating a report.",
                    409,
                    "selected_title",
                )
            research_object, material = build_wikidata_validated_material(
                profile,
                revision=request.selection_revision,
            )
            report = await self._executor.run(
                lambda: run_research_report_from_validated_materials(
                    research_object,
                    (material,),
                    providers[0],
                    providers[1],
                    budget_plan=selected_wikidata_profile_budget(),
                )
            )
            return SelectedWikidataResearchReportResult(
                research_source=SelectedWikidataResearchSource(
                    wikidata_qid=profile.qid,
                    title=profile.title,
                    selected_match_id=request.selected_match_id,
                    aggregation_revision=request.aggregation_revision,
                    selection_revision=request.selection_revision,
                ),
                report_result=report,
            )
        finally:
            self._active_guard.release()
