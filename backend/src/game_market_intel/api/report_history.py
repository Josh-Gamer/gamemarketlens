"""Strict capture and public API projection for automatic-report history."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal, cast

from pydantic import ConfigDict, Field, TypeAdapter, ValidationError

from game_market_intel.models import ContractModel
from game_market_intel.research_reports.published_results import (
    AutomaticReportFamily,
    AutomaticReportHistoryLineageRequest,
    AutomaticReportHistorySaveRequest,
    AutomaticReportProviderSummary,
    AutomaticReportSafeOperationMetadata,
    AutomaticReportSectionStatusSummary,
    AutomaticReportSourceSummary,
    EligibleAutomaticReportOperation,
    IgdbGameProfileOperationMetadata,
    IgdbSteamPlayerFeedbackBrowserOperationMetadata,
    IgdbSteamPlayerFeedbackOperationMetadata,
    IgdbSteamStoreBrowserOperationMetadata,
    IgdbSteamStoreOperationMetadata,
    IgdbWikidataGameProfileOperationMetadata,
    PublishedAutomaticReportJson,
    WikidataGameProfileOperationMetadata,
    canonical_public_json_bytes,
)
from game_market_intel.research_reports.regeneration_descriptors import (
    AutomaticReportRegenerationDescriptor,
)
from game_market_intel.services.report_history import (
    AutomaticReportHistoryDeleteResult,
    AutomaticReportHistoryDetail,
    AutomaticReportHistoryListResult,
    AutomaticReportHistoryService,
    AutomaticReportHistorySummary,
)
from game_market_intel.storage.errors import AutomaticReportHistoryError
from game_market_intel.storage.report_history_models import (
    AutomaticReportHistoryResultMetadataV2,
    AutomaticReportHistoryRetentionMetadata,
)

REPORT_HISTORY_PATH = "/api/research-reports/history"
MAX_REPORT_HISTORY_LIST_RESPONSE_BYTES = 64 * 1024
MAX_REPORT_HISTORY_DETAIL_RESPONSE_BYTES = 4 * 1024 * 1024
MAX_REPORT_HISTORY_DELETE_RESPONSE_BYTES = 64 * 1024

type AutomaticReportHistoryCaptureStatus = Literal[
    "saved", "not_configured", "save_failed"
]
type HistoryApiAction = Literal["list", "read", "delete"]

_REPORT_ID = re.compile(r"^report-[0-9a-f]{12}$")
_ELIGIBLE_OPERATIONS = frozenset(
    {
        "research_report_igdb_game_profile_run",
        "research_report_wikidata_game_profile_run",
        "research_report_igdb_wikidata_game_profile_run",
        "research_report_igdb_steam_store_profile_run",
        "research_report_igdb_steam_store_browser_page_run",
        "research_report_igdb_steam_store_player_feedback_run",
        "research_report_igdb_steam_store_player_feedback_browser_page_run",
    }
)
_BROWSER_HANDOFF = {
    "method": "webextension_active_tab",
    "capture_protocol": "steam_store_browser_parser_capsule_v1",
    "explicit_user_action": "send_current_steam_page",
    "user_completion_attestation": "manual_provider_access_outside_gmi",
    "backend_fetched_accepted_page": False,
    "challenge_automation_performed": False,
    "cookie_or_account_state_imported": False,
    "raw_capture_retained": False,
}


class AutomaticReportHistoryApiProjectionError(ValueError):
    """A completed public response could not be projected safely."""


class AutomaticReportHistoryEnvelopeSizeError(ValueError):
    """The worst-case public success envelope exceeded its existing cap."""


class _HistoryApiModel(ContractModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, strict=True, str_strip_whitespace=False
    )


class AutomaticReportHistoryPublicResearchObject(_HistoryApiModel):
    research_object_id: str = Field(pattern=r"^game-[0-9a-f]{12}$")
    title: str = Field(min_length=1, max_length=200)


class AutomaticReportHistoryPublicLineageSummary(_HistoryApiModel):
    root_report_id: str = Field(pattern=r"^report-[0-9a-f]{12}$")
    parent_report_id: str | None = Field(default=None, pattern=r"^report-[0-9a-f]{12}$")
    generation_number: int = Field(ge=0, le=1_000_000)


class AutomaticReportHistoryPublicSummary(_HistoryApiModel):
    report_id: str = Field(pattern=r"^report-[0-9a-f]{12}$")
    generation_operation: EligibleAutomaticReportOperation
    report_family: AutomaticReportFamily
    saved_at: str = Field(min_length=20, max_length=40)
    generated_at: str = Field(min_length=20, max_length=40)
    research_object: AutomaticReportHistoryPublicResearchObject
    lineage: AutomaticReportHistoryPublicLineageSummary


class AutomaticReportHistoryPublicListRetention(_HistoryApiModel):
    policy: Literal["global_latest_five"] = "global_latest_five"
    limit: Literal[5] = 5
    active_count: int = Field(ge=0, le=5)


class AutomaticReportHistoryListData(_HistoryApiModel):
    operation: Literal["research_report_history_list"] = "research_report_history_list"
    reports: tuple[AutomaticReportHistoryPublicSummary, ...] = Field(max_length=5)
    retention: AutomaticReportHistoryPublicListRetention
    cleanup_pending: bool


class AutomaticReportHistoryPublicLineage(_HistoryApiModel):
    refinement_kind: Literal["initial", "rerun_same_scope"]
    refinement_note: str | None = Field(default=None, min_length=1, max_length=500)
    root_report_id: str = Field(pattern=r"^report-[0-9a-f]{12}$")
    parent_report_id: str | None = Field(default=None, pattern=r"^report-[0-9a-f]{12}$")
    generation_number: int = Field(ge=0, le=1_000_000)


class AutomaticReportHistoryPublicRetention(_HistoryApiModel):
    policy: Literal["global_latest_five"] = "global_latest_five"
    limit: Literal[5] = 5
    automatic_ttl: Literal[False] = False
    application_layer_encryption: Literal[False] = False
    secure_erase_guaranteed: Literal[False] = False
    deletion_mode: Literal["best_effort_filesystem_delete"] = (
        "best_effort_filesystem_delete"
    )


class AutomaticReportHistoryPublicMetadata(_HistoryApiModel):
    public_schema_version: Literal["automatic_research_report_v1"]
    report_contract_version: Literal["general_game_report_v1"]
    outer_schema_version: Literal["selected_igdb_wikidata_research_report_v1"] | None
    sources: tuple[AutomaticReportSourceSummary, ...] = Field(
        min_length=1, max_length=12
    )
    section_statuses: AutomaticReportSectionStatusSummary
    provider: AutomaticReportProviderSummary
    operation_metadata: AutomaticReportSafeOperationMetadata
    lineage: AutomaticReportHistoryPublicLineage
    retention: AutomaticReportHistoryPublicRetention


class AutomaticReportHistoryRegenerationEligibility(_HistoryApiModel):
    status: Literal["available", "legacy_unavailable", "cleanup_pending"]
    execution_kind: Literal["direct", "browser_assisted"] | None


class AutomaticReportHistoryReadData(_HistoryApiModel):
    operation: Literal["research_report_history_read"] = "research_report_history_read"
    history: AutomaticReportHistoryPublicSummary
    rendered_markdown: str = Field(min_length=1, max_length=1_048_576)
    json_export: PublishedAutomaticReportJson
    metadata: AutomaticReportHistoryPublicMetadata
    regeneration_eligibility: AutomaticReportHistoryRegenerationEligibility
    cleanup_pending: bool


class AutomaticReportHistoryDeleteData(_HistoryApiModel):
    operation: Literal["research_report_history_delete"] = (
        "research_report_history_delete"
    )
    report_id: str = Field(pattern=r"^report-[0-9a-f]{12}$")
    deleted: Literal[True] = True
    cleanup_pending: bool


@dataclass(frozen=True)
class AutomaticReportHistoryWarning:
    category: Literal["report_history_capture", "report_history_cleanup"]
    message: str

    def public_dict(self) -> dict[str, str]:
        return {"category": self.category, "message": self.message}


CAPTURE_FAILURE_WARNING = AutomaticReportHistoryWarning(
    category="report_history_capture",
    message=(
        "The report was generated successfully, but it could not be saved to "
        "automatic-report history."
    ),
)
CLEANUP_PENDING_WARNING = AutomaticReportHistoryWarning(
    category="report_history_cleanup",
    message=(
        "The report was saved, but automatic-report history cleanup remains pending."
    ),
)


@dataclass(frozen=True)
class AutomaticReportHistoryCaptureOutcome:
    data: dict[str, Any]
    warning: AutomaticReportHistoryWarning | None
    worst_case_response_bytes: int


@dataclass(frozen=True)
class AutomaticReportHistoryApiErrorProjection:
    status_code: int
    category: Literal["report_history_record"]
    message: str
    field: str | None = None


_PUBLIC_JSON_ADAPTER: TypeAdapter[PublishedAutomaticReportJson] = TypeAdapter(
    PublishedAutomaticReportJson
)
_INITIAL_LINEAGE = AutomaticReportHistoryLineageRequest(
    refinement_kind="initial",
    parent_report_id=None,
    refinement_note=None,
)
_BROWSER_REGENERATION_OPERATIONS = frozenset(
    {
        "research_report_igdb_steam_store_browser_page_run",
        "research_report_igdb_steam_store_player_feedback_browser_page_run",
    }
)


def is_valid_report_id(report_id: str) -> bool:
    return _REPORT_ID.fullmatch(report_id) is not None


def capture_successful_automatic_report(
    data: dict[str, Any],
    *,
    existing_warnings: tuple[dict[str, str], ...],
    regeneration_descriptor: AutomaticReportRegenerationDescriptor,
    lineage: AutomaticReportHistoryLineageRequest = _INITIAL_LINEAGE,
    service: AutomaticReportHistoryService | None,
    response_byte_limit: int,
) -> AutomaticReportHistoryCaptureOutcome:
    """Size first, then attempt one non-fatal immutable history capture."""

    worst_case_data = dict(data)
    worst_case_data["history_capture"] = "save_failed"
    worst_case_warnings = (
        *existing_warnings,
        CAPTURE_FAILURE_WARNING.public_dict(),
    )
    worst_case_size = projected_history_success_envelope_size(
        worst_case_data, worst_case_warnings
    )
    if worst_case_size > response_byte_limit:
        raise AutomaticReportHistoryEnvelopeSizeError

    if service is None:
        return AutomaticReportHistoryCaptureOutcome(
            data=_with_capture_status(data, "not_configured"),
            warning=None,
            worst_case_response_bytes=worst_case_size,
        )

    try:
        request = automatic_report_history_save_request(
            data, regeneration_descriptor, lineage=lineage
        )
        result = service.save(request)
    except (
        AutomaticReportHistoryApiProjectionError,
        AutomaticReportHistoryError,
        ValidationError,
    ):
        return AutomaticReportHistoryCaptureOutcome(
            data=_with_capture_status(data, "save_failed"),
            warning=CAPTURE_FAILURE_WARNING,
            worst_case_response_bytes=worst_case_size,
        )

    return AutomaticReportHistoryCaptureOutcome(
        data=_with_capture_status(data, "saved"),
        warning=CLEANUP_PENDING_WARNING if result.cleanup_pending else None,
        worst_case_response_bytes=worst_case_size,
    )


def projected_history_success_envelope_size(
    data: dict[str, Any], warnings: tuple[dict[str, str], ...]
) -> int:
    try:
        serialized = json.dumps(
            {"data": data, "warnings": warnings, "errors": []},
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        )
        return len(serialized.encode("utf-8", "strict"))
    except (TypeError, ValueError, UnicodeError):
        raise AutomaticReportHistoryEnvelopeSizeError from None


def automatic_report_history_save_request(
    data: dict[str, Any],
    regeneration_descriptor: AutomaticReportRegenerationDescriptor,
    *,
    lineage: AutomaticReportHistoryLineageRequest = _INITIAL_LINEAGE,
) -> AutomaticReportHistorySaveRequest:
    operation_value = data.get("operation")
    if operation_value == "research_report_igdb_itad_price_snapshot_run":
        from game_market_intel.api.igdb_itad_price_report import itad_save_request

        return itad_save_request(data, regeneration_descriptor, lineage)
    if operation_value == "research_report_igdb_opencritic_critic_evidence_run":
        from game_market_intel.api.igdb_opencritic_report import opencritic_save_request

        return opencritic_save_request(data, regeneration_descriptor, lineage)
    if (
        not isinstance(operation_value, str)
        or operation_value not in _ELIGIBLE_OPERATIONS
    ):
        raise AutomaticReportHistoryApiProjectionError
    operation = cast(EligibleAutomaticReportOperation, operation_value)
    operation_metadata = _operation_metadata(operation, data)
    candidate = {
        "operation": operation,
        "rendered_markdown": data.get("rendered_markdown"),
        "json_export": data.get("json_export"),
        "run_metadata": data.get("run_metadata"),
        "operation_metadata": operation_metadata.model_dump(mode="json"),
        "regeneration_descriptor": regeneration_descriptor.model_dump(mode="json"),
        "lineage": lineage.model_dump(mode="json"),
    }
    try:
        payload = json.dumps(
            candidate,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        )
        return AutomaticReportHistorySaveRequest.model_validate_json(
            payload, strict=True
        )
    except (TypeError, ValueError, UnicodeError, ValidationError):
        raise AutomaticReportHistoryApiProjectionError from None


def history_list_data(
    result: AutomaticReportHistoryListResult,
) -> AutomaticReportHistoryListData:
    return AutomaticReportHistoryListData(
        reports=tuple(_summary(item) for item in result.reports),
        retention=AutomaticReportHistoryPublicListRetention(
            active_count=len(result.reports)
        ),
        cleanup_pending=result.cleanup_pending,
    )


def history_read_data(
    result: AutomaticReportHistoryDetail,
) -> AutomaticReportHistoryReadData:
    try:
        public_json = _PUBLIC_JSON_ADAPTER.validate_json(
            result.report_json_bytes, strict=True
        )
    except ValidationError:
        raise AutomaticReportHistoryApiProjectionError from None
    try:
        canonical_bytes = canonical_public_json_bytes(public_json)
    except ValueError:
        raise AutomaticReportHistoryApiProjectionError from None
    if canonical_bytes != result.report_json_bytes:
        raise AutomaticReportHistoryApiProjectionError
    metadata = result.result_metadata
    retention = _public_retention(metadata.retention)
    return AutomaticReportHistoryReadData(
        history=_summary(result.report),
        rendered_markdown=result.report_markdown,
        json_export=public_json,
        metadata=AutomaticReportHistoryPublicMetadata(
            public_schema_version=metadata.public_schema_version,
            report_contract_version=metadata.report_contract_version,
            outer_schema_version=metadata.outer_schema_version,
            sources=metadata.sources,
            section_statuses=metadata.section_statuses,
            provider=metadata.provider,
            operation_metadata=metadata.operation_metadata,
            lineage=AutomaticReportHistoryPublicLineage(
                refinement_kind=metadata.lineage.refinement_kind,
                refinement_note=metadata.lineage.refinement_note,
                root_report_id=metadata.lineage.root_report_id,
                parent_report_id=metadata.lineage.parent_report_id,
                generation_number=metadata.lineage.generation_number,
            ),
            retention=retention,
        ),
        regeneration_eligibility=_regeneration_eligibility(result),
        cleanup_pending=result.cleanup_pending,
    )


def _regeneration_eligibility(
    result: AutomaticReportHistoryDetail,
) -> AutomaticReportHistoryRegenerationEligibility:
    if result.cleanup_pending:
        return AutomaticReportHistoryRegenerationEligibility(
            status="cleanup_pending", execution_kind=None
        )
    if not isinstance(result.result_metadata, AutomaticReportHistoryResultMetadataV2):
        return AutomaticReportHistoryRegenerationEligibility(
            status="legacy_unavailable", execution_kind=None
        )
    return AutomaticReportHistoryRegenerationEligibility(
        status="available",
        execution_kind=(
            "browser_assisted"
            if result.report.operation in _BROWSER_REGENERATION_OPERATIONS
            else "direct"
        ),
    )


def history_delete_data(
    result: AutomaticReportHistoryDeleteResult,
) -> AutomaticReportHistoryDeleteData:
    return AutomaticReportHistoryDeleteData(
        report_id=result.deleted_report_id,
        cleanup_pending=result.cleanup_pending,
    )


def project_history_api_error(
    error: AutomaticReportHistoryError,
    *,
    action: HistoryApiAction,
) -> AutomaticReportHistoryApiErrorProjection:
    from game_market_intel.storage.errors import (  # local to keep mapping explicit
        AutomaticReportHistoryCleanupError,
        AutomaticReportHistoryNotFoundError,
        AutomaticReportHistoryValidationError,
        AutomaticReportHistoryVersionError,
        AutomaticReportHistoryWriteError,
    )

    if isinstance(error, AutomaticReportHistoryNotFoundError):
        return AutomaticReportHistoryApiErrorProjection(
            status_code=404,
            category="report_history_record",
            message="The requested automatic-report history record was not found.",
            field="report_id",
        )
    if isinstance(
        error,
        (AutomaticReportHistoryValidationError, AutomaticReportHistoryVersionError),
    ):
        return AutomaticReportHistoryApiErrorProjection(
            status_code=409,
            category="report_history_record",
            message="Automatic-report history could not be read safely.",
        )
    if isinstance(error, AutomaticReportHistoryCleanupError):
        return AutomaticReportHistoryApiErrorProjection(
            status_code=500,
            category="report_history_record",
            message="Automatic-report history cleanup remains unresolved.",
        )
    if isinstance(error, AutomaticReportHistoryWriteError):
        message = (
            "The automatic-report history record could not be deleted safely."
            if action == "delete"
            else "Automatic-report history could not be read safely."
        )
        return AutomaticReportHistoryApiErrorProjection(
            status_code=500,
            category="report_history_record",
            message=message,
        )
    return AutomaticReportHistoryApiErrorProjection(
        status_code=500,
        category="report_history_record",
        message="Automatic-report history could not be read safely.",
    )


def _with_capture_status(
    data: dict[str, Any], status: AutomaticReportHistoryCaptureStatus
) -> dict[str, Any]:
    projected = dict(data)
    projected["history_capture"] = status
    return projected


def _operation_metadata(
    operation: EligibleAutomaticReportOperation, data: dict[str, Any]
) -> AutomaticReportSafeOperationMetadata:
    if operation == "research_report_igdb_game_profile_run":
        source = _mapping(data.get("research_source"))
        return IgdbGameProfileOperationMetadata(
            igdb_source_id=_positive_integer_text(source.get("source_game_id"))
        )
    if operation == "research_report_wikidata_game_profile_run":
        source = _mapping(data.get("research_source"))
        return WikidataGameProfileOperationMetadata(
            wikidata_qid=_string(source.get("wikidata_qid")),
            selected_match_id=_string(source.get("selected_match_id")),
            aggregation_revision=_string(source.get("aggregation_revision")),
            selection_revision=_positive_integer(source.get("selection_revision")),
        )
    if operation == "research_report_igdb_wikidata_game_profile_run":
        return _combined_operation_metadata(data)
    if operation in {
        "research_report_igdb_steam_store_profile_run",
        "research_report_igdb_steam_store_browser_page_run",
    }:
        return _steam_store_operation_metadata(operation, data)
    return _player_feedback_operation_metadata(operation, data)


def _combined_operation_metadata(
    data: dict[str, Any],
) -> IgdbWikidataGameProfileOperationMetadata:
    outer = _mapping(data.get("json_export"))
    binding = _mapping(outer.get("selection_binding"))
    coverage = _mapping(outer.get("source_coverage"))
    report = _mapping(outer.get("report"))
    source_records = _sequence(report.get("source_records"))
    source_records_by_id: dict[str, dict[str, Any]] = {}
    for value in source_records:
        source = _mapping(value)
        source_id = _string(source.get("source_id"))
        if source_id in source_records_by_id:
            raise AutomaticReportHistoryApiProjectionError
        source_records_by_id[source_id] = source
    source_ids: dict[str, str] = {}
    for value in _sequence(coverage.get("sources")):
        coverage_item = _mapping(value)
        if coverage_item.get("status") != "collected":
            continue
        provider = _string(coverage_item.get("provider"))
        selected_source = source_records_by_id.get(
            _string(coverage_item.get("source_id"))
        )
        if selected_source is None:
            raise AutomaticReportHistoryApiProjectionError
        source_key = {
            "igdb": "igdb_game_profile",
            "wikidata": "wikidata_game_profile",
        }.get(provider)
        if source_key is None:
            raise AutomaticReportHistoryApiProjectionError
        if source_key in source_ids:
            raise AutomaticReportHistoryApiProjectionError
        source_ids[source_key] = _string(selected_source.get("provider_source_id"))
    conflict_groups = _sequence(outer.get("conflict_groups"))
    return IgdbWikidataGameProfileOperationMetadata(
        selected_match_id=_string(binding.get("selected_match_id")),
        aggregation_revision=_string(binding.get("aggregation_revision")),
        selection_revision=_positive_integer(binding.get("selection_revision")),
        igdb_source_id=source_ids.get("igdb_game_profile"),
        wikidata_qid=source_ids.get("wikidata_game_profile"),
        collected_source_count=_combined_source_count(
            coverage.get("collected_source_count")
        ),
        publication_mode=_combined_publication_mode(coverage.get("publication_mode")),
        conflict_group_count=len(conflict_groups),
    )


def _steam_store_operation_metadata(
    operation: EligibleAutomaticReportOperation, data: dict[str, Any]
) -> AutomaticReportSafeOperationMetadata:
    sources = _mapping(data.get("research_sources"))
    igdb = _mapping(sources.get("igdb_game_profile"))
    steam = _mapping(sources.get("steam_store_product_page"))
    coverage = _mapping(data.get("coverage"))
    igdb_source_id = _positive_integer_text(igdb.get("source_game_id"))
    steam_app_id = _positive_integer(steam.get("steam_app_id"))
    steam_expected_title = _string(steam.get("title"))
    collected_source_count = _exact_two(coverage.get("source_count"))
    if operation == "research_report_igdb_steam_store_browser_page_run":
        _validate_browser_handoff(data)
        return IgdbSteamStoreBrowserOperationMetadata(
            igdb_source_id=igdb_source_id,
            steam_app_id=steam_app_id,
            steam_expected_title=steam_expected_title,
            collected_source_count=collected_source_count,
        )
    return IgdbSteamStoreOperationMetadata(
        igdb_source_id=igdb_source_id,
        steam_app_id=steam_app_id,
        steam_expected_title=steam_expected_title,
        collected_source_count=collected_source_count,
    )


def _player_feedback_operation_metadata(
    operation: EligibleAutomaticReportOperation, data: dict[str, Any]
) -> AutomaticReportSafeOperationMetadata:
    sources = _mapping(data.get("research_sources"))
    igdb = _mapping(sources.get("igdb_game_profile"))
    steam = _mapping(sources.get("steam_store_product_page"))
    coverage = _mapping(data.get("coverage"))
    player_feedback = _mapping(coverage.get("player_feedback"))
    pairs = _sequence(player_feedback.get("language_pairs"))
    if len(pairs) != 2:
        raise AutomaticReportHistoryApiProjectionError
    english = _mapping(pairs[0])
    simplified_chinese = _mapping(pairs[1])
    if (
        english.get("language_code") != "english"
        or simplified_chinese.get("language_code") != "schinese"
    ):
        raise AutomaticReportHistoryApiProjectionError
    english_status = _feedback_status(english.get("status"))
    simplified_chinese_status = _feedback_status(simplified_chinese.get("status"))
    igdb_source_id = _positive_integer_text(igdb.get("source_game_id"))
    steam_app_id = _positive_integer(steam.get("steam_app_id"))
    steam_expected_title = _string(steam.get("title"))
    collected_language_pair_count = sum(
        value == "collected" for value in (english_status, simplified_chinese_status)
    )
    collected_source_count = _player_feedback_source_count(coverage.get("source_count"))
    if operation == (
        "research_report_igdb_steam_store_player_feedback_browser_page_run"
    ):
        _validate_browser_handoff(data)
        return IgdbSteamPlayerFeedbackBrowserOperationMetadata(
            igdb_source_id=igdb_source_id,
            steam_app_id=steam_app_id,
            steam_expected_title=steam_expected_title,
            collected_language_pair_count=collected_language_pair_count,
            collected_source_count=collected_source_count,
            english_status=english_status,
            simplified_chinese_status=simplified_chinese_status,
        )
    return IgdbSteamPlayerFeedbackOperationMetadata(
        igdb_source_id=igdb_source_id,
        steam_app_id=steam_app_id,
        steam_expected_title=steam_expected_title,
        collected_language_pair_count=collected_language_pair_count,
        collected_source_count=collected_source_count,
        english_status=english_status,
        simplified_chinese_status=simplified_chinese_status,
    )


def _validate_browser_handoff(data: dict[str, Any]) -> None:
    handoff = _mapping(data.get("source_handoff"))
    if handoff != _BROWSER_HANDOFF or tuple(handoff) != tuple(_BROWSER_HANDOFF):
        raise AutomaticReportHistoryApiProjectionError


def _summary(
    value: AutomaticReportHistorySummary,
) -> AutomaticReportHistoryPublicSummary:
    return AutomaticReportHistoryPublicSummary(
        report_id=value.report_id,
        generation_operation=value.operation,
        report_family=value.report_family,
        saved_at=_utc_text(value.saved_at),
        generated_at=_utc_text(value.generated_at),
        research_object=AutomaticReportHistoryPublicResearchObject(
            research_object_id=value.research_object_id,
            title=value.research_object_title,
        ),
        lineage=AutomaticReportHistoryPublicLineageSummary(
            root_report_id=value.root_report_id,
            parent_report_id=value.parent_report_id,
            generation_number=value.generation_number,
        ),
    )


def _public_retention(
    value: AutomaticReportHistoryRetentionMetadata,
) -> AutomaticReportHistoryPublicRetention:
    return AutomaticReportHistoryPublicRetention(
        policy=value.policy,
        limit=value.retention_limit,
        automatic_ttl=value.automatic_ttl,
        application_layer_encryption=value.application_layer_encryption,
        secure_erase_guaranteed=value.secure_erase_guaranteed,
        deletion_mode=value.deletion_mode,
    )


def _utc_text(value: datetime) -> str:
    text = value.isoformat()
    return text[:-6] + "Z" if text.endswith("+00:00") else text


def _mapping(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict) or any(not isinstance(key, str) for key in value):
        raise AutomaticReportHistoryApiProjectionError
    return cast(dict[str, Any], value)


def _sequence(value: Any) -> list[Any]:
    if not isinstance(value, list):
        raise AutomaticReportHistoryApiProjectionError
    return value


def _string(value: Any) -> str:
    if not isinstance(value, str):
        raise AutomaticReportHistoryApiProjectionError
    return value


def _positive_integer(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise AutomaticReportHistoryApiProjectionError
    return cast(int, value)


def _positive_integer_text(value: Any) -> str:
    return str(_positive_integer(value))


def _exact_two(value: Any) -> Literal[2]:
    if value != 2 or isinstance(value, bool):
        raise AutomaticReportHistoryApiProjectionError
    return 2


def _combined_source_count(value: Any) -> Literal[1, 2]:
    if value not in {1, 2} or isinstance(value, bool):
        raise AutomaticReportHistoryApiProjectionError
    return cast(Literal[1, 2], value)


def _player_feedback_source_count(value: Any) -> Literal[2, 4, 6]:
    if value not in {2, 4, 6} or isinstance(value, bool):
        raise AutomaticReportHistoryApiProjectionError
    return cast(Literal[2, 4, 6], value)


def _combined_publication_mode(
    value: Any,
) -> Literal["combined", "igdb_partial", "wikidata_partial"]:
    if value not in {"combined", "igdb_partial", "wikidata_partial"}:
        raise AutomaticReportHistoryApiProjectionError
    return cast(Literal["combined", "igdb_partial", "wikidata_partial"], value)


def _feedback_status(value: Any) -> Literal["collected", "source_unavailable"]:
    if value not in {"collected", "source_unavailable"}:
        raise AutomaticReportHistoryApiProjectionError
    return cast(Literal["collected", "source_unavailable"], value)
