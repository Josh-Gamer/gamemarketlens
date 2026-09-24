"""Typed storage-only normalization for successful selected-game publications."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Annotated, Literal

from pydantic import ConfigDict, Field, model_validator

from game_market_intel.models import ContractModel
from game_market_intel.research_reports.export import (
    render_automatic_research_report_json,
)
from game_market_intel.research_reports.joint_report import (
    JointOperationMetadata,
    JointReport,
    JointReportExport,
    JointRunMetadata,
    JointSectionStatusSummary,
)
from game_market_intel.research_reports.models import (
    AutomaticResearchReportExport,
    ReportId,
    ResearchObjectId,
    SectionStatus,
    SourceFamily,
    SourceId,
)
from game_market_intel.research_reports.regeneration_descriptors import (
    AutomaticReportRegenerationDescriptor,
    IgdbGameProfileRegenerationDescriptor,
    IgdbSteamPlayerFeedbackBrowserRegenerationDescriptor,
    IgdbSteamPlayerFeedbackRegenerationDescriptor,
    IgdbSteamStoreBrowserRegenerationDescriptor,
    IgdbSteamStoreRegenerationDescriptor,
    IgdbWikidataGameProfileRegenerationDescriptor,
    WikidataGameProfileRegenerationDescriptor,
    regeneration_scope_sha256,
)
from game_market_intel.research_reports.selected_igdb_itad_export import (
    SelectedIgdbItadPriceSnapshotExport,
)
from game_market_intel.research_reports.selected_igdb_opencritic_export import (
    SelectedIgdbOpenCriticExport,
)
from game_market_intel.research_reports.selected_igdb_wikidata_export import (
    SelectedIgdbWikidataResearchReportJsonExport,
    render_selected_igdb_wikidata_outer_markdown,
)
from game_market_intel.sources.itad_projection import ItadBinding
from game_market_intel.sources.opencritic_critic import OpenCriticBinding

EligibleAutomaticReportOperation = Literal[
    "research_report_joint_game_evidence_run",
    "research_report_igdb_game_profile_run",
    "research_report_igdb_itad_price_snapshot_run",
    "research_report_igdb_opencritic_critic_evidence_run",
    "research_report_wikidata_game_profile_run",
    "research_report_igdb_wikidata_game_profile_run",
    "research_report_igdb_steam_store_profile_run",
    "research_report_igdb_steam_store_browser_page_run",
    "research_report_igdb_steam_store_player_feedback_run",
    "research_report_igdb_steam_store_player_feedback_browser_page_run",
]
AutomaticReportFamily = Literal[
    "joint_game_evidence",
    "igdb_game_profile",
    "igdb_itad_price_snapshot",
    "igdb_opencritic_critic_evidence",
    "wikidata_game_profile",
    "igdb_wikidata_game_profile",
    "igdb_steam_store_profile",
    "igdb_steam_store_browser_profile",
    "igdb_steam_player_feedback",
    "igdb_steam_player_feedback_browser",
]
RefinementKind = Literal["initial", "rerun_same_scope"]

OPERATION_REPORT_FAMILY: dict[
    EligibleAutomaticReportOperation, AutomaticReportFamily
] = {
    "research_report_joint_game_evidence_run": "joint_game_evidence",
    "research_report_igdb_game_profile_run": "igdb_game_profile",
    "research_report_igdb_itad_price_snapshot_run": "igdb_itad_price_snapshot",
    "research_report_igdb_opencritic_critic_evidence_run": (
        "igdb_opencritic_critic_evidence"
    ),
    "research_report_wikidata_game_profile_run": "wikidata_game_profile",
    "research_report_igdb_wikidata_game_profile_run": ("igdb_wikidata_game_profile"),
    "research_report_igdb_steam_store_profile_run": "igdb_steam_store_profile",
    "research_report_igdb_steam_store_browser_page_run": (
        "igdb_steam_store_browser_profile"
    ),
    "research_report_igdb_steam_store_player_feedback_run": (
        "igdb_steam_player_feedback"
    ),
    "research_report_igdb_steam_store_player_feedback_browser_page_run": (
        "igdb_steam_player_feedback_browser"
    ),
}


class PublishedAutomaticReportValidationError(ValueError):
    """A successful public projection failed the defensive storage boundary."""


class _PublishedModel(ContractModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, strict=True, str_strip_whitespace=False
    )


class AutomaticReportRunMetadata(_PublishedModel):
    schema_version: Literal["automatic_research_report_v1"]
    report_contract_version: Literal["general_game_report_v1"]
    report_id: ReportId
    generated_at: datetime
    provider: Literal["mock", "openai"]
    provider_mode: Literal["offline", "online"]
    extractor_model: str = Field(min_length=1, max_length=200)
    extractor_prompt_version: str = Field(min_length=1, max_length=200)
    synthesizer_model: str = Field(min_length=1, max_length=200)
    synthesizer_prompt_version: str = Field(min_length=1, max_length=200)
    provider_call_count: int = Field(ge=0, le=2)

    @model_validator(mode="after")
    def validate_generated_at(self) -> AutomaticReportRunMetadata:
        if self.generated_at.tzinfo is None or self.generated_at.utcoffset() is None:
            raise ValueError("generated_at must be timezone-aware")
        if self.generated_at.utcoffset() != UTC.utcoffset(self.generated_at):
            raise ValueError("generated_at must use UTC")
        return self


class AutomaticReportHistoryLineageRequest(_PublishedModel):
    refinement_kind: RefinementKind = "initial"
    parent_report_id: ReportId | None = None
    refinement_note: str | None = Field(default=None, min_length=1, max_length=500)

    @model_validator(mode="after")
    def validate_shape(self) -> AutomaticReportHistoryLineageRequest:
        if self.refinement_kind == "initial" and self.parent_report_id is not None:
            raise ValueError("initial history cannot name a parent")
        if self.refinement_kind == "rerun_same_scope" and self.parent_report_id is None:
            raise ValueError("rerun_same_scope requires a parent")
        return self


class IgdbGameProfileOperationMetadata(_PublishedModel):
    report_family: Literal["igdb_game_profile"] = "igdb_game_profile"
    igdb_source_id: str = Field(pattern=r"^[1-9][0-9]{0,19}$")
    browser_assisted: Literal[False] = False


class WikidataGameProfileOperationMetadata(_PublishedModel):
    report_family: Literal["wikidata_game_profile"] = "wikidata_game_profile"
    wikidata_qid: str = Field(pattern=r"^Q[1-9][0-9]{0,19}$")
    selected_match_id: str = Field(pattern=r"^gim-[0-9a-f]{12}$")
    aggregation_revision: str = Field(pattern=r"^agr-[0-9a-f]{12}$")
    selection_revision: int = Field(gt=0)
    browser_assisted: Literal[False] = False


class IgdbWikidataGameProfileOperationMetadata(_PublishedModel):
    report_family: Literal["igdb_wikidata_game_profile"] = "igdb_wikidata_game_profile"
    selected_match_id: str = Field(pattern=r"^gim-[0-9a-f]{12}$")
    aggregation_revision: str = Field(pattern=r"^agr-[0-9a-f]{12}$")
    selection_revision: int = Field(gt=0)
    igdb_source_id: str | None = Field(default=None, pattern=r"^[1-9][0-9]{0,19}$")
    wikidata_qid: str | None = Field(default=None, pattern=r"^Q[1-9][0-9]{0,19}$")
    requested_source_count: Literal[2] = 2
    collected_source_count: Literal[1, 2]
    publication_mode: Literal["combined", "igdb_partial", "wikidata_partial"]
    conflict_group_count: int = Field(ge=0, le=3)
    browser_assisted: Literal[False] = False

    @model_validator(mode="after")
    def validate_coverage(self) -> IgdbWikidataGameProfileOperationMetadata:
        present = int(self.igdb_source_id is not None) + int(
            self.wikidata_qid is not None
        )
        if present != self.collected_source_count:
            raise ValueError("combined source identifiers do not match coverage")
        expected = {
            "combined": (True, True),
            "igdb_partial": (True, False),
            "wikidata_partial": (False, True),
        }[self.publication_mode]
        if expected != (
            self.igdb_source_id is not None,
            self.wikidata_qid is not None,
        ):
            raise ValueError("combined publication mode does not match source IDs")
        return self


class IgdbSteamStoreOperationMetadata(_PublishedModel):
    report_family: Literal["igdb_steam_store_profile"] = "igdb_steam_store_profile"
    igdb_source_id: str = Field(pattern=r"^[1-9][0-9]{0,19}$")
    steam_app_id: int = Field(gt=0, le=4_294_967_295)
    steam_expected_title: str = Field(min_length=1, max_length=200)
    requested_source_count: Literal[2] = 2
    collected_source_count: Literal[2] = 2
    browser_assisted: Literal[False] = False


class IgdbSteamStoreBrowserOperationMetadata(_PublishedModel):
    report_family: Literal["igdb_steam_store_browser_profile"] = (
        "igdb_steam_store_browser_profile"
    )
    igdb_source_id: str = Field(pattern=r"^[1-9][0-9]{0,19}$")
    steam_app_id: int = Field(gt=0, le=4_294_967_295)
    steam_expected_title: str = Field(min_length=1, max_length=200)
    requested_source_count: Literal[2] = 2
    collected_source_count: Literal[2] = 2
    browser_assisted: Literal[True] = True


class IgdbSteamPlayerFeedbackOperationMetadata(_PublishedModel):
    report_family: Literal["igdb_steam_player_feedback"] = "igdb_steam_player_feedback"
    igdb_source_id: str = Field(pattern=r"^[1-9][0-9]{0,19}$")
    steam_app_id: int = Field(gt=0, le=4_294_967_295)
    steam_expected_title: str = Field(min_length=1, max_length=200)
    requested_language_pair_count: Literal[2] = 2
    collected_language_pair_count: int = Field(ge=0, le=2)
    collected_source_count: Literal[2, 4, 6]
    english_status: Literal["collected", "source_unavailable"]
    simplified_chinese_status: Literal["collected", "source_unavailable"]
    browser_assisted: Literal[False] = False


class IgdbSteamPlayerFeedbackBrowserOperationMetadata(_PublishedModel):
    report_family: Literal["igdb_steam_player_feedback_browser"] = (
        "igdb_steam_player_feedback_browser"
    )
    igdb_source_id: str = Field(pattern=r"^[1-9][0-9]{0,19}$")
    steam_app_id: int = Field(gt=0, le=4_294_967_295)
    steam_expected_title: str = Field(min_length=1, max_length=200)
    requested_language_pair_count: Literal[2] = 2
    collected_language_pair_count: int = Field(ge=0, le=2)
    collected_source_count: Literal[2, 4, 6]
    english_status: Literal["collected", "source_unavailable"]
    simplified_chinese_status: Literal["collected", "source_unavailable"]
    browser_assisted: Literal[True] = True


class IgdbItadPriceSnapshotMetadata(_PublishedModel):
    report_family: Literal["igdb_itad_price_snapshot"] = "igdb_itad_price_snapshot"
    binding: ItadBinding
    browser_assisted: Literal[False] = False


class IgdbOpenCriticMetadata(_PublishedModel):
    report_family: Literal["igdb_opencritic_critic_evidence"] = (
        "igdb_opencritic_critic_evidence"
    )
    binding: OpenCriticBinding
    browser_assisted: Literal[False] = False


type AutomaticReportSafeOperationMetadata = Annotated[
    JointOperationMetadata
    | IgdbGameProfileOperationMetadata
    | IgdbItadPriceSnapshotMetadata
    | IgdbOpenCriticMetadata
    | WikidataGameProfileOperationMetadata
    | IgdbWikidataGameProfileOperationMetadata
    | IgdbSteamStoreOperationMetadata
    | IgdbSteamStoreBrowserOperationMetadata
    | IgdbSteamPlayerFeedbackOperationMetadata
    | IgdbSteamPlayerFeedbackBrowserOperationMetadata,
    Field(discriminator="report_family"),
]

type PublishedAutomaticReportJson = Annotated[
    JointReportExport
    | AutomaticResearchReportExport
    | SelectedIgdbWikidataResearchReportJsonExport
    | SelectedIgdbItadPriceSnapshotExport
    | SelectedIgdbOpenCriticExport,
    Field(discriminator="schema_version"),
]
type PublishedReportRunMetadata = Annotated[
    AutomaticReportRunMetadata | JointRunMetadata,
    Field(discriminator="schema_version"),
]


class AutomaticReportHistorySaveRequest(_PublishedModel):
    operation: EligibleAutomaticReportOperation
    rendered_markdown: str = Field(min_length=1, max_length=1_048_576)
    json_export: PublishedAutomaticReportJson
    run_metadata: PublishedReportRunMetadata
    operation_metadata: AutomaticReportSafeOperationMetadata
    regeneration_descriptor: AutomaticReportRegenerationDescriptor
    lineage: AutomaticReportHistoryLineageRequest = Field(
        default_factory=AutomaticReportHistoryLineageRequest
    )


class _LegacyAutomaticReportHistoryValidationRequest(_PublishedModel):
    operation: EligibleAutomaticReportOperation
    rendered_markdown: str = Field(min_length=1, max_length=1_048_576)
    json_export: PublishedAutomaticReportJson
    run_metadata: AutomaticReportRunMetadata
    operation_metadata: AutomaticReportSafeOperationMetadata
    lineage: AutomaticReportHistoryLineageRequest


class AutomaticReportResearchObjectSummary(_PublishedModel):
    research_object_id: ResearchObjectId
    title: str = Field(min_length=1, max_length=200)
    canonical_source: str = Field(min_length=1, max_length=100)
    canonical_source_id: str = Field(min_length=1, max_length=200)
    revision: int = Field(gt=0)


class AutomaticReportSourceSummary(_PublishedModel):
    source_id: SourceId
    source_family: SourceFamily | Literal["price_snapshot", "professional_critic"]
    source_type: str = Field(min_length=1, max_length=100)
    provider_source_id: str = Field(min_length=1, max_length=200)
    language: str | None = Field(default=None, min_length=1, max_length=50)
    platform: str | None = Field(default=None, min_length=1, max_length=100)
    region: str | None = Field(default=None, min_length=1, max_length=100)


class AutomaticReportSectionStatusSummary(_PublishedModel):
    available: int = Field(ge=0, le=12)
    insufficient_evidence: int = Field(ge=0, le=12)
    not_collected: int = Field(ge=0, le=12)
    source_unavailable: int = Field(ge=0, le=12)
    conflicting_sources: int = Field(ge=0, le=12)

    @model_validator(mode="after")
    def validate_total(self) -> AutomaticReportSectionStatusSummary:
        if (
            sum(
                (
                    self.available,
                    self.insufficient_evidence,
                    self.not_collected,
                    self.source_unavailable,
                    self.conflicting_sources,
                )
            )
            != 12
        ):
            raise ValueError("section status counts must total twelve")
        return self


class AutomaticReportProviderSummary(_PublishedModel):
    provider: Literal["mock", "openai"]
    mode: Literal["offline", "online"]
    extractor_model: str = Field(min_length=1, max_length=200)
    extractor_prompt_version: str = Field(min_length=1, max_length=200)
    synthesizer_model: str = Field(min_length=1, max_length=200)
    synthesizer_prompt_version: str = Field(min_length=1, max_length=200)
    provider_call_count: int = Field(ge=0, le=2)


@dataclass(frozen=True)
class PersistedAutomaticReportCandidate:
    report_id: str
    operation: EligibleAutomaticReportOperation
    report_family: AutomaticReportFamily
    report: AutomaticResearchReportExport | JointReport
    outer_report: (
        JointReportExport
        | SelectedIgdbWikidataResearchReportJsonExport
        | SelectedIgdbItadPriceSnapshotExport
        | SelectedIgdbOpenCriticExport
        | None
    )
    run_metadata: PublishedReportRunMetadata
    operation_metadata: AutomaticReportSafeOperationMetadata
    regeneration_descriptor: AutomaticReportRegenerationDescriptor | None
    lineage_request: AutomaticReportHistoryLineageRequest
    research_object: AutomaticReportResearchObjectSummary
    sources: tuple[AutomaticReportSourceSummary, ...]
    section_statuses: AutomaticReportSectionStatusSummary | JointSectionStatusSummary
    provider: AutomaticReportProviderSummary
    scope_sha256: str
    report_markdown_bytes: bytes
    report_json_bytes: bytes


def canonical_public_json_bytes(value: PublishedAutomaticReportJson) -> bytes:
    """Match the current browser `JSON.stringify(value, null, 2) + "\n"` contract."""

    try:
        text = (
            json.dumps(
                value.model_dump(mode="json"),
                ensure_ascii=False,
                indent=2,
                sort_keys=False,
                allow_nan=False,
            )
            + "\n"
        )
        return text.encode("utf-8", "strict")
    except (TypeError, ValueError, UnicodeError):
        raise PublishedAutomaticReportValidationError(
            "The published automatic-report JSON is not canonical."
        ) from None


def normalize_published_automatic_report(
    request: AutomaticReportHistorySaveRequest,
) -> PersistedAutomaticReportCandidate:
    """Validate and reduce one v2 save request to a storage-safe candidate."""

    return _normalize_published_automatic_report(request)


def normalize_legacy_published_automatic_report(
    *,
    operation: EligibleAutomaticReportOperation,
    rendered_markdown: str,
    json_export: PublishedAutomaticReportJson,
    run_metadata: AutomaticReportRunMetadata | JointRunMetadata,
    operation_metadata: AutomaticReportSafeOperationMetadata,
    lineage: AutomaticReportHistoryLineageRequest,
) -> PersistedAutomaticReportCandidate:
    """Revalidate one already persisted v1 bundle without inventing intent."""

    if not isinstance(run_metadata, AutomaticReportRunMetadata):
        raise PublishedAutomaticReportValidationError("Legacy run metadata mismatch.")
    return _normalize_published_automatic_report(
        _LegacyAutomaticReportHistoryValidationRequest(
            operation=operation,
            rendered_markdown=rendered_markdown,
            json_export=json_export,
            run_metadata=run_metadata,
            operation_metadata=operation_metadata,
            lineage=lineage,
        )
    )


def _normalize_published_automatic_report(
    request: AutomaticReportHistorySaveRequest
    | _LegacyAutomaticReportHistoryValidationRequest,
) -> PersistedAutomaticReportCandidate:
    if request.operation == "research_report_joint_game_evidence_run":
        from game_market_intel.research_reports.joint_publication import (
            normalize_joint_publication,
        )

        if not isinstance(request, AutomaticReportHistorySaveRequest):
            raise PublishedAutomaticReportValidationError("Joint requires metadata v2.")
        return normalize_joint_publication(request)
    if not isinstance(request.run_metadata, AutomaticReportRunMetadata):
        raise PublishedAutomaticReportValidationError("Legacy run metadata mismatch.")
    if request.operation == "research_report_igdb_itad_price_snapshot_run":
        from game_market_intel.research_reports.itad_publication import (
            normalize_itad_publication,
        )

        if not isinstance(request, AutomaticReportHistorySaveRequest):
            raise PublishedAutomaticReportValidationError("ITAD requires metadata v2.")
        return normalize_itad_publication(request)
    if request.operation == "research_report_igdb_opencritic_critic_evidence_run":
        from game_market_intel.research_reports.opencritic_publication import (
            normalize_opencritic_publication,
        )

        if not isinstance(request, AutomaticReportHistorySaveRequest):
            raise PublishedAutomaticReportValidationError(
                "OpenCritic requires metadata v2."
            )
        return normalize_opencritic_publication(request)
    family = OPERATION_REPORT_FAMILY[request.operation]
    if request.operation_metadata.report_family != family:
        raise PublishedAutomaticReportValidationError(
            "The operation metadata does not match the selected report family."
        )
    outer = (
        request.json_export
        if isinstance(request.json_export, SelectedIgdbWikidataResearchReportJsonExport)
        else None
    )
    report = outer.report if outer is not None else request.json_export
    if not isinstance(report, AutomaticResearchReportExport):
        raise PublishedAutomaticReportValidationError(
            "The published report uses an unsupported schema."
        )
    is_combined = request.operation == (
        "research_report_igdb_wikidata_game_profile_run"
    )
    if is_combined != (outer is not None):
        raise PublishedAutomaticReportValidationError(
            "The operation does not match its public JSON wrapper."
        )

    try:
        render_automatic_research_report_json(report)
    except ValueError:
        raise PublishedAutomaticReportValidationError(
            "The nested automatic report failed publication validation."
        ) from None
    _validate_run_metadata(request.run_metadata, report)
    markdown = outer.markdown if outer is not None else report.markdown
    if markdown != request.rendered_markdown:
        raise PublishedAutomaticReportValidationError(
            "The published Markdown does not match the public JSON export."
        )
    if outer is not None:
        expected_outer_markdown = render_selected_igdb_wikidata_outer_markdown(
            outer.selection_binding,
            outer.source_coverage,
            outer.conflict_groups,
            report.markdown,
        )
        if outer.markdown != expected_outer_markdown:
            raise PublishedAutomaticReportValidationError(
                "The combined outer Markdown is not deterministic."
            )
    markdown_bytes = _canonical_markdown_bytes(markdown)
    json_bytes = canonical_public_json_bytes(request.json_export)
    if len(json_bytes) > 1_048_576:
        raise PublishedAutomaticReportValidationError(
            "The published automatic-report JSON exceeds its storage bound."
        )
    _validate_operation_metadata(request.operation_metadata, report, outer)
    regeneration_descriptor = (
        request.regeneration_descriptor
        if isinstance(request, AutomaticReportHistorySaveRequest)
        else None
    )
    if regeneration_descriptor is not None:
        _validate_regeneration_descriptor(
            regeneration_descriptor,
            request.operation,
            family,
            request.operation_metadata,
            report,
            outer,
        )

    statuses: dict[SectionStatus, int] = {
        "available": 0,
        "insufficient_evidence": 0,
        "not_collected": 0,
        "source_unavailable": 0,
        "conflicting_sources": 0,
    }
    for section in report.sections:
        statuses[section.status] += 1
    section_summary = AutomaticReportSectionStatusSummary(**statuses)
    research_object = AutomaticReportResearchObjectSummary(
        research_object_id=report.research_object.research_object_id,
        title=report.research_object.title,
        canonical_source=report.research_object.canonical_source,
        canonical_source_id=report.research_object.canonical_source_id,
        revision=report.research_object.revision,
    )
    sources = tuple(
        AutomaticReportSourceSummary(
            source_id=source.source_id,
            source_family=source.source_family,
            source_type=source.source_type,
            provider_source_id=source.provider_source_id,
            language=source.language,
            platform=source.platform,
            region=source.region,
        )
        for source in report.source_records
    )
    metadata = report.provider_metadata
    provider = AutomaticReportProviderSummary(
        provider=metadata.provider,
        mode=metadata.mode,
        extractor_model=metadata.extractor_model,
        extractor_prompt_version=metadata.extractor_prompt_version,
        synthesizer_model=metadata.synthesizer_model,
        synthesizer_prompt_version=metadata.synthesizer_prompt_version,
        provider_call_count=metadata.provider_call_count,
    )
    scope_sha256 = (
        regeneration_scope_sha256(regeneration_descriptor)
        if regeneration_descriptor is not None
        else legacy_scope_sha256(family, research_object, request.operation_metadata)
    )
    return PersistedAutomaticReportCandidate(
        report_id=report.report_id,
        operation=request.operation,
        report_family=family,
        report=report,
        outer_report=outer,
        run_metadata=request.run_metadata,
        operation_metadata=request.operation_metadata,
        regeneration_descriptor=regeneration_descriptor,
        lineage_request=request.lineage,
        research_object=research_object,
        sources=sources,
        section_statuses=section_summary,
        provider=provider,
        scope_sha256=scope_sha256,
        report_markdown_bytes=markdown_bytes,
        report_json_bytes=json_bytes,
    )


def _validate_regeneration_descriptor(
    descriptor: AutomaticReportRegenerationDescriptor,
    operation: EligibleAutomaticReportOperation,
    family: AutomaticReportFamily,
    metadata: AutomaticReportSafeOperationMetadata,
    report: AutomaticResearchReportExport,
    outer: SelectedIgdbWikidataResearchReportJsonExport | None,
) -> None:
    if descriptor.operation != operation or descriptor.report_family != family:
        raise PublishedAutomaticReportValidationError(
            "The regeneration descriptor does not match the report operation."
        )
    revision = report.research_object.revision
    if isinstance(descriptor, IgdbGameProfileRegenerationDescriptor):
        compatible = (
            isinstance(metadata, IgdbGameProfileOperationMetadata)
            and str(descriptor.igdb_id) == metadata.igdb_source_id
            and descriptor.research_object_revision == revision
        )
    elif isinstance(descriptor, WikidataGameProfileRegenerationDescriptor):
        compatible = (
            isinstance(metadata, WikidataGameProfileOperationMetadata)
            and descriptor.wikidata_qid == metadata.wikidata_qid
            and descriptor.selected_match_id == metadata.selected_match_id
            and descriptor.aggregation_revision == metadata.aggregation_revision
            and descriptor.selection_revision == metadata.selection_revision
            and descriptor.selection_revision == revision
        )
    elif isinstance(descriptor, IgdbWikidataGameProfileRegenerationDescriptor):
        binding = outer.selection_binding if outer is not None else None
        compatible = (
            isinstance(metadata, IgdbWikidataGameProfileOperationMetadata)
            and binding is not None
            and descriptor.selected_match_id == binding.selected_match_id
            and descriptor.selected_title == binding.selected_title
            and descriptor.match_classification == binding.match_classification
            and descriptor.aggregation_revision == binding.aggregation_revision
            and descriptor.selection_revision == binding.selection_revision
            and descriptor.selection_revision == revision
            and descriptor.member_source_references[0].provider_record_id
            == (
                metadata.wikidata_qid
                or descriptor.member_source_references[0].provider_record_id
            )
            and str(descriptor.member_source_references[1].provider_record_id)
            == (
                metadata.igdb_source_id
                or str(descriptor.member_source_references[1].provider_record_id)
            )
        )
    elif isinstance(
        descriptor,
        (
            IgdbSteamStoreRegenerationDescriptor,
            IgdbSteamStoreBrowserRegenerationDescriptor,
            IgdbSteamPlayerFeedbackRegenerationDescriptor,
            IgdbSteamPlayerFeedbackBrowserRegenerationDescriptor,
        ),
    ):
        compatible = (
            isinstance(
                metadata,
                (
                    IgdbSteamStoreOperationMetadata,
                    IgdbSteamStoreBrowserOperationMetadata,
                    IgdbSteamPlayerFeedbackOperationMetadata,
                    IgdbSteamPlayerFeedbackBrowserOperationMetadata,
                ),
            )
            and str(descriptor.igdb_id) == metadata.igdb_source_id
            and descriptor.steam_app_id == metadata.steam_app_id
            and descriptor.steam_expected_title == metadata.steam_expected_title
            and descriptor.research_object_revision == revision
        )
    else:
        compatible = False
    if not compatible:
        raise PublishedAutomaticReportValidationError(
            "The regeneration descriptor is incompatible with the public report."
        )


def _validate_run_metadata(
    actual: AutomaticReportRunMetadata,
    report: AutomaticResearchReportExport,
) -> None:
    expected = AutomaticReportRunMetadata(
        schema_version=report.schema_version,
        report_contract_version=report.report_contract_version,
        report_id=report.report_id,
        generated_at=report.generated_at,
        provider=report.provider_metadata.provider,
        provider_mode=report.provider_metadata.mode,
        extractor_model=report.provider_metadata.extractor_model,
        extractor_prompt_version=report.provider_metadata.extractor_prompt_version,
        synthesizer_model=report.provider_metadata.synthesizer_model,
        synthesizer_prompt_version=(
            report.provider_metadata.synthesizer_prompt_version
        ),
        provider_call_count=report.provider_metadata.provider_call_count,
    )
    if actual != expected:
        raise PublishedAutomaticReportValidationError(
            "The run metadata does not match the completed report."
        )


def _canonical_markdown_bytes(markdown: str) -> bytes:
    if markdown.startswith("\ufeff") or "\r" in markdown or not markdown.endswith("\n"):
        raise PublishedAutomaticReportValidationError(
            "The published Markdown is not canonical LF text."
        )
    try:
        payload = markdown.encode("utf-8", "strict")
    except UnicodeError:
        raise PublishedAutomaticReportValidationError(
            "The published Markdown is not strict UTF-8."
        ) from None
    if len(payload) > 1_048_576:
        raise PublishedAutomaticReportValidationError(
            "The published Markdown exceeds its storage bound."
        )
    return payload


def _validate_operation_metadata(
    metadata: AutomaticReportSafeOperationMetadata,
    report: AutomaticResearchReportExport,
    outer: SelectedIgdbWikidataResearchReportJsonExport | None,
) -> None:
    source_ids = {source.provider_source_id for source in report.source_records}
    if isinstance(metadata, IgdbGameProfileOperationMetadata):
        required = {metadata.igdb_source_id}
    elif isinstance(metadata, WikidataGameProfileOperationMetadata):
        required = {metadata.wikidata_qid}
    elif isinstance(metadata, IgdbWikidataGameProfileOperationMetadata):
        if outer is None:
            raise PublishedAutomaticReportValidationError(
                "Combined metadata requires the combined public wrapper."
            )
        required = {
            value
            for value in (metadata.igdb_source_id, metadata.wikidata_qid)
            if value is not None
        }
        if (
            metadata.selected_match_id != outer.selection_binding.selected_match_id
            or metadata.aggregation_revision
            != outer.selection_binding.aggregation_revision
            or metadata.selection_revision != outer.selection_binding.selection_revision
            or metadata.requested_source_count
            != outer.source_coverage.requested_source_count
            or metadata.collected_source_count
            != outer.source_coverage.collected_source_count
            or metadata.publication_mode != outer.source_coverage.publication_mode
            or metadata.conflict_group_count != len(outer.conflict_groups)
        ):
            raise PublishedAutomaticReportValidationError(
                "Combined safe metadata does not match the public wrapper."
            )
        coverage_by_provider = {
            item.provider: item for item in outer.source_coverage.sources
        }
        if set(coverage_by_provider) != {"igdb", "wikidata"}:
            raise PublishedAutomaticReportValidationError(
                "Combined source coverage must identify each provider once."
            )
        report_source_ids = {source.source_id for source in report.source_records}
        collected_providers = {
            item.provider
            for item in outer.source_coverage.sources
            if item.status == "collected"
        }
        expected_collected = {
            provider
            for provider, present in (
                ("igdb", metadata.igdb_source_id is not None),
                ("wikidata", metadata.wikidata_qid is not None),
            )
            if present
        }
        if collected_providers != expected_collected:
            raise PublishedAutomaticReportValidationError(
                "Combined source coverage does not match safe provider identity."
            )
        for item in outer.source_coverage.sources:
            if item.status == "collected":
                if (
                    item.source_id is None
                    or item.source_id not in report_source_ids
                    or item.source_error_code is not None
                ):
                    raise PublishedAutomaticReportValidationError(
                        "Collected combined coverage is not bound to the public report."
                    )
            elif item.source_id is not None or item.source_error_code is None:
                raise PublishedAutomaticReportValidationError(
                    "Unavailable combined coverage has an invalid safe summary."
                )
    elif isinstance(
        metadata,
        (
            IgdbSteamStoreOperationMetadata,
            IgdbSteamStoreBrowserOperationMetadata,
            IgdbSteamPlayerFeedbackOperationMetadata,
            IgdbSteamPlayerFeedbackBrowserOperationMetadata,
        ),
    ):
        required = {metadata.igdb_source_id, str(metadata.steam_app_id)}
        if isinstance(
            metadata,
            (
                IgdbSteamPlayerFeedbackOperationMetadata,
                IgdbSteamPlayerFeedbackBrowserOperationMetadata,
            ),
        ):
            expected_pairs = int(metadata.english_status == "collected") + int(
                metadata.simplified_chinese_status == "collected"
            )
            if (
                metadata.collected_language_pair_count != expected_pairs
                or metadata.collected_source_count != 2 + (2 * expected_pairs)
            ):
                raise PublishedAutomaticReportValidationError(
                    "Player-feedback safe coverage is inconsistent."
                )
    else:
        raise PublishedAutomaticReportValidationError(
            "The operation metadata uses an unsupported family."
        )
    if not required.issubset(source_ids):
        raise PublishedAutomaticReportValidationError(
            "The safe operation source IDs do not match the public report."
        )


def legacy_scope_sha256(
    family: AutomaticReportFamily,
    research_object: AutomaticReportResearchObjectSummary,
    metadata: AutomaticReportSafeOperationMetadata,
) -> str:
    payload = {
        "scope_version": 1,
        "report_family": family,
        "research_object": research_object.model_dump(mode="json"),
        "operation_metadata": metadata.model_dump(mode="json"),
    }
    canonical = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        allow_nan=False,
        separators=(",", ":"),
    ).encode("utf-8", "strict")
    return hashlib.sha256(canonical).hexdigest()
