"""G11C exact-ID IGDB plus exact-QID Wikidata report coordination."""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
import threading
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Literal, Protocol, cast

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
    G11cPublicationMode,
    selected_igdb_wikidata_profile_budget,
)
from game_market_intel.research_reports.g11c_comparison import (
    G11cComparisonResult,
    G11cConflictGroup,
    compare_g11c_sources,
)
from game_market_intel.research_reports.ids import (
    content_sha256,
    create_research_object_id,
    create_source_id_from_components,
)
from game_market_intel.research_reports.igdb_fact_projector import (
    IgdbStructuredFactProjector,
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
    ValidatedProjectedSourceMaterial,
    ValidatedWikidataProjectedSourceMaterial,
    build_selected_igdb_segments,
    build_selected_wikidata_segments,
)
from game_market_intel.research_reports.wikidata_fact_projector import (
    WikidataStructuredFactProjector,
)
from game_market_intel.services.research_reports import (
    ResearchReportPipelineError,
    run_research_report_from_validated_materials,
)
from game_market_intel.sources.igdb_game_profile import (
    IgdbGameProfileSourceError,
    IgdbGameProfileSourceService,
    ProjectedIgdbGameProfile,
)
from game_market_intel.sources.wikidata_game_profile import (
    ProjectedWikidataGameProfile,
    WikidataGameProfileSourceError,
    WikidataGameProfileSourceService,
)

G11C_SOURCE_STAGE_TIMEOUT_SECONDS = 36.0
_QID = re.compile(r"^Q[1-9][0-9]*$")
_MATCH_ID = re.compile(r"^gim-[0-9a-f]{12}$")
_RECORD_ID = re.compile(r"^pir-[0-9a-f]{12}$")
_AGGREGATION_REVISION = re.compile(r"^agr-[0-9a-f]{12}$")
_LANGUAGE = re.compile(r"^[a-z]{2,3}(?:-[a-z0-9]{1,8})*$")
_URL_ADAPTER: TypeAdapter[AnyHttpUrl] = TypeAdapter(AnyHttpUrl)
_G11C_IGDB_PROJECTION_SCOPE = (
    "Exact-ID IGDB game-profile metadata is bounded to the typed projection; "
    "G11C outer source coverage and relation status state whether the selected "
    "Wikidata member was also collected."
)

G11cSourceErrorCode = Literal[
    "identity_authentication",
    "source_timeout",
    "source_rate_limited",
    "source_upstream",
    "source_response_invalid",
]


class G11cWikidataMemberSourceReference(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    provider: Literal["wikidata"]
    record_id: str
    provider_record_id: str
    selected_record_title: str

    @field_validator("record_id")
    @classmethod
    def validate_record_id(cls, value: str) -> str:
        if _RECORD_ID.fullmatch(value) is None:
            raise ValueError("invalid provider record ID")
        return value

    @field_validator("provider_record_id")
    @classmethod
    def validate_provider_record_id(cls, value: str) -> str:
        if _QID.fullmatch(value) is None:
            raise ValueError("invalid Wikidata QID")
        return value

    @field_validator("selected_record_title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        return normalize_bounded_text(
            value, minimum_scalars=1, maximum_scalars=300, maximum_bytes=1_200
        )


class G11cIgdbMemberSourceReference(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    provider: Literal["igdb"]
    record_id: str
    provider_record_id: int = Field(gt=0)
    selected_record_title: str

    @field_validator("record_id")
    @classmethod
    def validate_record_id(cls, value: str) -> str:
        if _RECORD_ID.fullmatch(value) is None:
            raise ValueError("invalid provider record ID")
        return value

    @field_validator("selected_record_title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        return normalize_bounded_text(
            value, minimum_scalars=1, maximum_scalars=300, maximum_bytes=1_200
        )


class SelectedIgdbWikidataResearchReportRequest(BaseModel):
    """Strict stateless binding to one selected two-member G11A identity."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    selected_match_id: str
    selected_title: str
    match_classification: Literal["strong_match", "possible_match"]
    aggregation_revision: str
    selection_revision: int = Field(gt=0)
    member_source_references: tuple[
        G11cWikidataMemberSourceReference, G11cIgdbMemberSourceReference
    ]
    requested_language: str

    @field_validator("member_source_references", mode="before")
    @classmethod
    def validate_member_source_reference_array(cls, value: object) -> object:
        if isinstance(value, list):
            return tuple(value)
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
            value, minimum_scalars=1, maximum_scalars=180, maximum_bytes=720
        )

    @field_validator("requested_language")
    @classmethod
    def validate_requested_language(cls, value: str) -> str:
        if _LANGUAGE.fullmatch(value) is None:
            raise ValueError("invalid normalized language")
        return value

    @property
    def wikidata_member(self) -> G11cWikidataMemberSourceReference:
        return self.member_source_references[0]

    @property
    def igdb_member(self) -> G11cIgdbMemberSourceReference:
        return self.member_source_references[1]


class G11cSourceCoverageItem(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    provider: Literal["igdb", "wikidata"]
    status: Literal["collected", "unavailable", "failed"]
    source_id: str | None = Field(default=None, pattern=r"^src-[0-9a-f]{12}$")
    source_error_code: G11cSourceErrorCode | None = None
    explanation: str = Field(min_length=1, max_length=400)


class G11cSourceCoverage(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    requested_source_count: Literal[2] = 2
    collected_source_count: Literal[1, 2]
    publication_mode: G11cPublicationMode
    independent_triangulation: Literal[False] = False
    sources: tuple[G11cSourceCoverageItem, G11cSourceCoverageItem]
    limitation_codes: tuple[
        Literal["source_local_fact_representation_incomplete"], ...
    ] = ()


class G11cSourceRevalidation(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    provider: Literal["igdb", "wikidata"]
    status: Literal["revalidated", "unavailable", "failed"]
    source_error_code: G11cSourceErrorCode | None = None


class G11cSelectionBinding(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    binding_mode: Literal[
        "stateless_self_consistency_and_fresh_source_revalidation"
    ] = "stateless_self_consistency_and_fresh_source_revalidation"
    selected_match_id: str
    selected_title: str
    match_classification: Literal["strong_match", "possible_match"]
    aggregation_revision: str
    selection_revision: int
    source_revalidation_status: tuple[G11cSourceRevalidation, G11cSourceRevalidation]
    fresh_cross_source_relation: Literal["revalidated", "relation_unverified"]
    historical_aggregation_revalidated: Literal[False] = False


@dataclass(frozen=True)
class SelectedIgdbWikidataResearchReportResult:
    selection_binding: G11cSelectionBinding
    source_coverage: G11cSourceCoverage
    conflict_groups: tuple[G11cConflictGroup, ...]
    report_result: ResearchReportResult
    warnings: tuple[Literal["cross_source_relation_unverified"], ...]


@dataclass(frozen=True)
class SelectedIgdbWikidataResearchReportError(Exception):
    category: Literal[
        "research_report_busy",
        "source_identity_mismatch",
        "identity_configuration",
        "identity_busy",
        "identity_cleanup_uncertain",
        "identity_authentication",
        "source_timeout",
        "source_rate_limited",
        "source_upstream",
        "source_response_invalid",
    ]
    message: str
    status_code: int
    field: str | None = None


class IgdbGameProfileSource(Protocol):
    async def acquire(self, igdb_id: int) -> ProjectedIgdbGameProfile: ...


class WikidataGameProfileSource(Protocol):
    async def acquire(
        self, qid: str, requested_language: str
    ) -> ProjectedWikidataGameProfile: ...


ProviderFactory = Callable[
    [AppSettings], tuple[StructuredFactExtractor, ResearchReportSynthesizer]
]


@dataclass(frozen=True)
class _SourceAttempt:
    provider: Literal["igdb", "wikidata"]
    profile: ProjectedIgdbGameProfile | ProjectedWikidataGameProfile | None
    error_code: G11cSourceErrorCode | None
    message: str

    @property
    def collected(self) -> bool:
        return self.profile is not None


def _normalized(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).casefold().strip().split())


def _expected_match_id(request: SelectedIgdbWikidataResearchReportRequest) -> str:
    payload = {
        "schema": "g11a-match-v1",
        "aggregation_revision": request.aggregation_revision,
        "classification": request.match_classification,
        "member_record_ids": sorted(
            member.record_id for member in request.member_source_references
        ),
    }
    digest = hashlib.sha256(
        json.dumps(
            payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8", "strict")
    ).hexdigest()
    return f"gim-{digest[:12]}"


def _research_object(
    request: SelectedIgdbWikidataResearchReportRequest,
) -> ResearchObject:
    value = ResearchObjectInput(
        title=request.selected_title,
        canonical_source="Provider-neutral selected game identity",
        canonical_source_id=request.selected_match_id,
        canonical_url=_URL_ADAPTER.validate_python(
            f"https://www.wikidata.org/wiki/{request.wikidata_member.provider_record_id}"
        ),
        revision=request.selection_revision,
    )
    return ResearchObject(
        **value.model_dump(), research_object_id=create_research_object_id(value)
    )


def _igdb_material(
    research_object: ResearchObject,
    profile: ProjectedIgdbGameProfile,
    *,
    publication_mode: G11cPublicationMode,
) -> ValidatedIgdbProjectedSourceMaterial:
    projection = profile.structured_projection
    projection_limitations = projection.projection_limitations
    if not projection_limitations:
        raise ResearchReportPipelineError(
            "The G11C IGDB projection scope is missing.",
            kind="citation_validation",
        )
    projection = replace(
        projection,
        projection_limitations=(
            _G11C_IGDB_PROJECTION_SCOPE,
            *projection_limitations[1:],
        ),
    )
    content_text = json.dumps(
        projection.canonical_dict(),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    digest = content_sha256(content_text)
    source_id = create_source_id_from_components(
        research_object,
        source_key="igdb-game-profile",
        canonical_url=profile.canonical_url,
        provider_source_id=str(profile.source_game_id),
        content_digest=digest,
    )
    combined = publication_mode == "combined"
    record = SourceRecord(
        source_id=source_id,
        research_object_id=research_object.research_object_id,
        research_object_revision=research_object.revision,
        source_family="identity_official_metadata",
        source_type="igdb_game_profile",
        source_label=f"IGDB {profile.title}",
        canonical_url=_URL_ADAPTER.validate_python(profile.canonical_url),
        provider_source_id=str(profile.source_game_id),
        retrieved_at=profile.retrieved_at,
        published_at=None,
        language=None,
        platform=None,
        region=None,
        time_scope="Current G11C exact-ID IGDB game-profile snapshot",
        attribution="IGDB — third-party game database metadata",
        reuse_note=(
            "Third-party IGDB game-database metadata; not an official developer or "
            "publisher statement. This G11C run keeps it as a separate exact-ID "
            "Source Record beside the exact-QID Wikidata Source Record. Deterministic "
            "facts use only the bounded typed projection; optional extraction sees "
            "bounded summary/storyline segments and may add at most three source-local "
            "drafts. Neither source is a fallback, truth winner, or independent "
            "triangulation."
            if combined
            else "Third-party IGDB game-database metadata; not an official developer "
            "or publisher statement. This G11C two-profile-source attempt collected "
            "only the exact-ID IGDB Source Record; Wikidata unavailability remains "
            "explicit in outer coverage. Deterministic facts use the bounded typed "
            "projection; optional extraction may add at most three source-local "
            "drafts. IGDB does not substitute for the missing source, and the "
            "cross-source relation remains unverified."
        ),
        content_sha256=digest,
        safe_excerpt=content_text[:500],
    )
    material = ValidatedSourceMaterial(source_record=record, content_text=content_text)
    return ValidatedIgdbProjectedSourceMaterial(
        material=material,
        structured_projection=projection,
        limitation_events=profile.limitation_events,
        unstructured_segments=build_selected_igdb_segments(
            source_id, projection, two_source=False
        ),
    )


def _wikidata_material(
    research_object: ResearchObject,
    profile: ProjectedWikidataGameProfile,
    *,
    publication_mode: G11cPublicationMode,
) -> ValidatedWikidataProjectedSourceMaterial:
    digest = content_sha256(profile.content_text)
    source_id = create_source_id_from_components(
        research_object,
        source_key="wikidata-game-profile",
        canonical_url=profile.canonical_url,
        provider_source_id=profile.qid,
        content_digest=digest,
    )
    combined = publication_mode == "combined"
    record = SourceRecord(
        source_id=source_id,
        research_object_id=research_object.research_object_id,
        research_object_revision=research_object.revision,
        source_family="identity_official_metadata",
        source_type="wikidata_game_profile",
        source_label=f"Wikidata {profile.title}",
        canonical_url=_URL_ADAPTER.validate_python(profile.canonical_url),
        provider_source_id=profile.qid,
        retrieved_at=profile.retrieved_at,
        published_at=None,
        language=profile.title_language,
        platform=None,
        region=None,
        time_scope=(
            "Current G11C exact-QID Wikidata entity and bounded linked-label snapshot"
        ),
        attribution="Wikidata — community-maintained structured data (CC0)",
        reuse_note=(
            "Community-maintained Wikidata structured data under CC0; not an official "
            "developer or publisher statement. This G11C run keeps it as a separate "
            "exact-QID Source Record beside the exact-ID IGDB Source Record. Exact "
            "QIDs and entity URLs remain authoritative; at most one same-source labels "
            "batch may improve readability, and optional extraction may add one "
            "description fact. Neither source is a fallback, truth winner, or "
            "independent triangulation."
            if combined
            else "Community-maintained Wikidata structured data under CC0; not an "
            "official developer or publisher statement. This G11C two-profile-source "
            "attempt collected only the exact-QID Wikidata Source Record; IGDB "
            "unavailability remains explicit in outer coverage. Exact QIDs and entity "
            "URLs remain authoritative; optional extraction may add one description "
            "fact. Wikidata does not substitute for the missing source, and the "
            "cross-source relation remains unverified."
        ),
        content_sha256=digest,
        safe_excerpt=profile.content_text[:500],
    )
    material = ValidatedSourceMaterial(
        source_record=record, content_text=profile.content_text
    )
    return ValidatedWikidataProjectedSourceMaterial(
        material=material,
        structured_projection=profile.structured_projection,
        limitation_events=profile.limitation_events,
        unstructured_segments=build_selected_wikidata_segments(
            source_id, profile.structured_projection
        ),
    )


def _coverage_item(
    attempt: _SourceAttempt, material: ValidatedProjectedSourceMaterial | None
) -> G11cSourceCoverageItem:
    if material is not None:
        return G11cSourceCoverageItem(
            provider=attempt.provider,
            status="collected",
            source_id=material.material.source_record.source_id,
            explanation=f"{attempt.provider.title()} exact source was collected.",
        )
    return G11cSourceCoverageItem(
        provider=attempt.provider,
        status="failed",
        source_error_code=attempt.error_code,
        explanation=attempt.message,
    )


class SelectedIgdbWikidataResearchReportService:
    """Preflight, sequentially reacquire, revalidate, compare, and publish."""

    def __init__(
        self,
        igdb_source_service: IgdbGameProfileSourceService | IgdbGameProfileSource,
        wikidata_source_service: WikidataGameProfileSourceService
        | WikidataGameProfileSource,
        settings: AppSettings,
        *,
        openai_client: OpenAIClient | None = None,
        provider_factory: ProviderFactory | None = None,
    ) -> None:
        self._igdb_source_service = igdb_source_service
        self._wikidata_source_service = wikidata_source_service
        self._settings = settings
        self._openai_client = openai_client
        self._provider_factory = provider_factory
        self._active_guard = threading.Lock()

    def _providers(self) -> tuple[StructuredFactExtractor, ResearchReportSynthesizer]:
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
                preset_id="selected_igdb_wikidata_profile_v1",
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

    async def _acquire_igdb(self, igdb_id: int, timeout: float) -> _SourceAttempt:
        try:
            profile = await asyncio.wait_for(
                self._igdb_source_service.acquire(igdb_id), timeout=timeout
            )
            return _SourceAttempt(
                "igdb", profile, None, "IGDB exact source was collected."
            )
        except TimeoutError:
            return _SourceAttempt(
                "igdb",
                None,
                "source_timeout",
                "IGDB did not finish within its bounded deadline.",
            )
        except IgdbGameProfileSourceError as exc:
            if exc.category in {
                "identity_configuration",
                "identity_busy",
                "identity_cleanup_uncertain",
            }:
                raise SelectedIgdbWikidataResearchReportError(
                    exc.category, exc.message, exc.status_code
                ) from None
            return _SourceAttempt(
                "igdb", None, cast(G11cSourceErrorCode, exc.category), exc.message
            )

    async def _acquire_wikidata(
        self, qid: str, language: str, timeout: float
    ) -> _SourceAttempt:
        try:
            profile = await asyncio.wait_for(
                self._wikidata_source_service.acquire(qid, language), timeout=timeout
            )
            return _SourceAttempt(
                "wikidata", profile, None, "Wikidata exact source was collected."
            )
        except TimeoutError:
            return _SourceAttempt(
                "wikidata",
                None,
                "source_timeout",
                "Wikidata did not finish within its bounded deadline.",
            )
        except WikidataGameProfileSourceError as exc:
            return _SourceAttempt(
                "wikidata", None, cast(G11cSourceErrorCode, exc.category), exc.message
            )

    async def run(
        self, request: SelectedIgdbWikidataResearchReportRequest
    ) -> SelectedIgdbWikidataResearchReportResult:
        if not self._active_guard.acquire(blocking=False):
            raise SelectedIgdbWikidataResearchReportError(
                "research_report_busy",
                "Another combined selected-game automatic report is active.",
                409,
            )
        try:
            if request.selected_match_id != _expected_match_id(request):
                raise SelectedIgdbWikidataResearchReportError(
                    "source_identity_mismatch",
                    "The selected match binding is not self-consistent. Resolve and "
                    "select the game again.",
                    409,
                    "selected_match_id",
                )
            if request.selected_title != request.igdb_member.selected_record_title:
                raise SelectedIgdbWikidataResearchReportError(
                    "source_identity_mismatch",
                    "The selected title is not self-consistent with the selected "
                    "provider-neutral match. Resolve and select the game again.",
                    409,
                    "selected_title",
                )
            providers = self._providers()
            started = asyncio.get_running_loop().time()
            igdb_attempt = await self._acquire_igdb(
                request.igdb_member.provider_record_id,
                G11C_SOURCE_STAGE_TIMEOUT_SECONDS,
            )
            remaining = G11C_SOURCE_STAGE_TIMEOUT_SECONDS - (
                asyncio.get_running_loop().time() - started
            )
            wikidata_attempt = (
                await self._acquire_wikidata(
                    request.wikidata_member.provider_record_id,
                    request.requested_language,
                    max(0.001, remaining),
                )
                if remaining > 0
                else _SourceAttempt(
                    "wikidata",
                    None,
                    "source_timeout",
                    "Wikidata did not finish within its bounded deadline.",
                )
            )
            if not igdb_attempt.collected and not wikidata_attempt.collected:
                failed = igdb_attempt if igdb_attempt.error_code else wikidata_attempt
                raise SelectedIgdbWikidataResearchReportError(
                    cast(G11cSourceErrorCode, failed.error_code), failed.message, 503
                )

            igdb_profile = cast(ProjectedIgdbGameProfile | None, igdb_attempt.profile)
            wikidata_profile = cast(
                ProjectedWikidataGameProfile | None, wikidata_attempt.profile
            )
            if igdb_profile is not None and (
                igdb_profile.source_game_id != request.igdb_member.provider_record_id
                or _normalized(igdb_profile.title)
                != _normalized(request.igdb_member.selected_record_title)
            ):
                raise SelectedIgdbWikidataResearchReportError(
                    "source_identity_mismatch",
                    "The selected IGDB member no longer matches the fresh exact-ID "
                    "source.",
                    409,
                    "member_source_references[1]",
                )
            if wikidata_profile is not None and (
                wikidata_profile.qid != request.wikidata_member.provider_record_id
                or _normalized(request.wikidata_member.selected_record_title)
                not in {
                    _normalized(value) for value in wikidata_profile.title_candidates
                }
            ):
                raise SelectedIgdbWikidataResearchReportError(
                    "source_identity_mismatch",
                    "The selected Wikidata member no longer matches the fresh "
                    "exact-QID source.",
                    409,
                    "member_source_references[0]",
                )

            relation: Literal["revalidated", "relation_unverified", "contradicted"]
            if igdb_profile is None or wikidata_profile is None:
                relation = "relation_unverified"
            elif request.match_classification == "strong_match":
                identifiers = wikidata_profile.structured_projection.igdb_game_ids
                relation = (
                    "revalidated"
                    if str(igdb_profile.source_game_id) in identifiers
                    else "contradicted"
                    if identifiers
                    else "relation_unverified"
                )
            else:
                igdb_titles = {_normalized(igdb_profile.title)}
                wikidata_titles = {
                    _normalized(value) for value in wikidata_profile.title_candidates
                }
                relation = (
                    "revalidated"
                    if igdb_titles.intersection(wikidata_titles)
                    else "relation_unverified"
                )
            if relation == "contradicted":
                raise SelectedIgdbWikidataResearchReportError(
                    "source_identity_mismatch",
                    "The fresh exact sources contradict the selected strong relation. "
                    "Resolve and select the game again.",
                    409,
                    "fresh_cross_source_relation",
                )

            publication_mode: G11cPublicationMode = (
                "combined"
                if igdb_profile is not None and wikidata_profile is not None
                else "igdb_partial"
                if igdb_profile is not None
                else "wikidata_partial"
            )
            research_object = _research_object(request)
            igdb_material = (
                _igdb_material(
                    research_object, igdb_profile, publication_mode=publication_mode
                )
                if igdb_profile is not None
                else None
            )
            wikidata_material = (
                _wikidata_material(
                    research_object,
                    wikidata_profile,
                    publication_mode=publication_mode,
                )
                if wikidata_profile is not None
                else None
            )
            materials = tuple(
                material
                for material in (igdb_material, wikidata_material)
                if material is not None
            )
            deterministic = (
                IgdbStructuredFactProjector(
                    scope="g11c_combined"
                    if publication_mode == "combined"
                    else "g11c_partial"
                ).project(igdb_material)
                if igdb_material is not None
                else ()
            )
            if wikidata_material is not None:
                deterministic = (
                    *deterministic,
                    *WikidataStructuredFactProjector(
                        scope="g11c_combined"
                        if publication_mode == "combined"
                        else "g11c_partial"
                    ).project(wikidata_material),
                )
            comparison = G11cComparisonResult(deterministic, (), ())
            if igdb_material is not None and wikidata_material is not None:
                comparison = compare_g11c_sources(
                    igdb_material,
                    wikidata_material,
                    deterministic,
                    selected_match_id=request.selected_match_id,
                    aggregation_revision=request.aggregation_revision,
                    selection_revision=request.selection_revision,
                )
            report = run_research_report_from_validated_materials(
                research_object,
                cast(tuple[ValidatedProjectedSourceMaterial, ...], materials),
                providers[0],
                providers[1],
                budget_plan=selected_igdb_wikidata_profile_budget(publication_mode),
                deterministic_drafts_override=comparison.drafts,
            )
            coverage = G11cSourceCoverage(
                collected_source_count=cast(Literal[1, 2], len(materials)),
                publication_mode=publication_mode,
                sources=(
                    _coverage_item(igdb_attempt, igdb_material),
                    _coverage_item(wikidata_attempt, wikidata_material),
                ),
                limitation_codes=comparison.limitation_codes,
            )
            revalidation = tuple(
                G11cSourceRevalidation(
                    provider=attempt.provider,
                    status="revalidated" if material is not None else "failed",
                    source_error_code=attempt.error_code,
                )
                for attempt, material in (
                    (igdb_attempt, igdb_material),
                    (wikidata_attempt, wikidata_material),
                )
            )
            binding = G11cSelectionBinding(
                selected_match_id=request.selected_match_id,
                selected_title=request.selected_title,
                match_classification=request.match_classification,
                aggregation_revision=request.aggregation_revision,
                selection_revision=request.selection_revision,
                source_revalidation_status=cast(
                    tuple[G11cSourceRevalidation, G11cSourceRevalidation],
                    revalidation,
                ),
                fresh_cross_source_relation=relation,
            )
            warnings: tuple[Literal["cross_source_relation_unverified"], ...] = (
                ("cross_source_relation_unverified",)
                if relation == "relation_unverified"
                else ()
            )
            return SelectedIgdbWikidataResearchReportResult(
                selection_binding=binding,
                source_coverage=coverage,
                conflict_groups=comparison.conflict_groups,
                report_result=report,
                warnings=warnings,
            )
        finally:
            self._active_guard.release()
