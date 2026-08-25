"""Local-only FastAPI wrapper over the existing shared service paths."""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable, Sequence
from contextlib import suppress
from dataclasses import dataclass
from datetime import datetime
from typing import Annotated, Any, Literal, cast

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.exception_handlers import (
    http_exception_handler,
    request_validation_exception_handler,
)
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, ValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import Response

from game_market_intel.api.game_identity_matches import (
    GAME_IDENTITY_MATCH_RESOLVE_PATH,
    MAX_GAME_IDENTITY_MATCH_RESPONSE_BYTES,
)
from game_market_intel.api.igdb_game_profile_report import (
    IGDB_GAME_PROFILE_REPORT_PATH,
    selected_igdb_research_report_run_data,
)
from game_market_intel.api.igdb_steam_player_feedback_report import (
    IGDB_STEAM_PLAYER_FEEDBACK_REPORT_PATH,
    player_feedback_current_response_warnings,
    selected_igdb_steam_player_feedback_run_data,
)
from game_market_intel.api.igdb_steam_player_feedback_user_page import (
    IGDB_STEAM_PLAYER_FEEDBACK_USER_PAGE_PATH,
    player_feedback_browser_cancel_data,
    player_feedback_browser_pairing_data,
    player_feedback_browser_report_run_data,
)
from game_market_intel.api.igdb_steam_store_report import (
    IGDB_STEAM_STORE_REPORT_PATH,
    selected_igdb_steam_research_report_run_data,
)
from game_market_intel.api.igdb_steam_store_user_page import (
    IGDB_STEAM_STORE_USER_PAGE_PATH,
    SteamBrowserHandoffApiError,
    parse_steam_browser_handoff_request,
    steam_browser_cancel_data,
    steam_browser_pairing_data,
    steam_browser_report_run_data,
)
from game_market_intel.api.igdb_wikidata_game_profile_report import (
    IGDB_WIKIDATA_GAME_PROFILE_REPORT_PATH,
    selected_igdb_wikidata_research_report_run_data,
)
from game_market_intel.api.project_records import (
    ProjectCreateRequest,
    create_project_data,
    create_project_result,
    decision_context_data,
    delete_project_data,
    list_projects_data,
    show_project_data,
)
from game_market_intel.api.report_history import (
    MAX_REPORT_HISTORY_DELETE_RESPONSE_BYTES,
    MAX_REPORT_HISTORY_DETAIL_RESPONSE_BYTES,
    MAX_REPORT_HISTORY_LIST_RESPONSE_BYTES,
    REPORT_HISTORY_PATH,
    AutomaticReportHistoryApiProjectionError,
    AutomaticReportHistoryEnvelopeSizeError,
    capture_successful_automatic_report,
    history_delete_data,
    history_list_data,
    history_read_data,
    is_valid_report_id,
    project_history_api_error,
)
from game_market_intel.api.report_regeneration import (
    MAX_REGENERATION_INTENT_RESPONSE_BYTES,
    REPORT_REGENERATION_DIRECT_RUN_PATH,
    REPORT_REGENERATION_INTENT_CREATE_PATH,
    REPORT_REGENERATION_PLAYER_FEEDBACK_USER_PAGE_PATH,
    REPORT_REGENERATION_STEAM_STORE_USER_PAGE_PATH,
    RegenerationBrowserBeginRequest,
    ReportRegenerationApiError,
    parse_regeneration_browser_request,
    parse_regeneration_intent_run_request,
    regeneration_browser_cancel_data,
    regeneration_browser_pairing_data,
    regeneration_intent_data,
)
from game_market_intel.api.research_report_examples import (
    MAX_RESEARCH_REPORT_API_RESPONSE_BYTES,
    RESEARCH_REPORT_EXAMPLE_RUN_PATH,
    RESEARCH_REPORT_EXAMPLES_PATH,
    find_research_report_example,
    projected_success_envelope_size,
    research_report_example_catalogue_data,
    research_report_example_run_data,
)
from game_market_intel.api.wikidata_game_profile_report import (
    WIKIDATA_GAME_PROFILE_REPORT_PATH,
    selected_wikidata_research_report_run_data,
)
from game_market_intel.config import AppSettings, load_settings
from game_market_intel.examples import (
    EXAMPLE_PACKS,
    ExamplePack,
    get_example_pack_by_cli_id,
    run_example_pack_analysis,
)
from game_market_intel.identity import (
    GameIdentityMatchResolveRequest,
    GameIdentityMatchService,
    GameIdentityMatchServiceError,
    GameIdentityMatchServiceResult,
    HttpxIgdbIdentityTransport,
    HttpxWikidataIdentityClient,
    IdentityCredentials,
    IdentityResolveRequest,
    IdentityResolverService,
    IdentityServiceError,
    IdentityServiceResult,
    IdentityTransport,
    WikidataIdentityClient,
    WikidataIdentityResolveRequest,
    WikidataIdentityService,
    WikidataIdentityServiceError,
    WikidataIdentityServiceResult,
)
from game_market_intel.identity.models import MAX_PROJECTED_RESPONSE_BYTES
from game_market_intel.identity.wikidata_models import (
    MAX_PROJECTED_RESPONSE_BYTES as MAX_WIKIDATA_RESPONSE_BYTES,
)
from game_market_intel.ingestion import (
    MAX_UPLOAD_BYTES,
    CustomInputError,
    CustomInputPreview,
    preview_custom_inputs,
)
from game_market_intel.models import AnalysisExport, AnalysisResult
from game_market_intel.research_reports.models import ResearchReportResult
from game_market_intel.research_reports.published_results import (
    AutomaticReportHistoryLineageRequest,
)
from game_market_intel.research_reports.regeneration_descriptors import (
    AutomaticReportRegenerationDescriptor,
)
from game_market_intel.services.analysis import (
    AnalysisPipelineError,
    run_custom_analysis,
)
from game_market_intel.services.projects import (
    ProjectCaptureConflictError,
    ProjectPersistenceService,
)
from game_market_intel.services.report_history import (
    AutomaticReportHistoryService,
    AutomaticReportRegenerationContext,
)
from game_market_intel.services.report_regeneration_descriptors import (
    build_igdb_game_profile_descriptor,
    build_igdb_steam_player_feedback_browser_descriptor,
    build_igdb_steam_player_feedback_descriptor,
    build_igdb_steam_store_browser_descriptor,
    build_igdb_steam_store_descriptor,
    build_igdb_wikidata_game_profile_descriptor,
    build_wikidata_game_profile_descriptor,
)
from game_market_intel.services.report_regeneration_intents import (
    RegenerationBrowserContextCoordinator,
    RegenerationIntentBinding,
    RegenerationIntentCoordinator,
    ReportRegenerationIntentError,
    execution_kind_for_operation,
)
from game_market_intel.services.report_regeneration_requests import (
    ReportRegenerationDescriptorError,
    request_from_regeneration_descriptor,
)
from game_market_intel.services.research_reports import (
    ResearchReportPipelineError,
    run_research_report_example,
)
from game_market_intel.services.selected_igdb_research_report import (
    SelectedIgdbResearchReportError,
    SelectedIgdbResearchReportRequest,
    SelectedIgdbResearchReportService,
)
from game_market_intel.services.selected_igdb_steam_browser_research_report import (
    SelectedIgdbSteamBrowserResearchReportError,
    SelectedIgdbSteamBrowserResearchReportService,
)
from game_market_intel.services.selected_igdb_steam_player_feedback_browser_research_report import (  # noqa: E501
    SelectedIgdbSteamPlayerFeedbackBrowserResearchReportService,
)
from game_market_intel.services.selected_igdb_steam_player_feedback_research_report import (  # noqa: E501
    SelectedIgdbSteamPlayerFeedbackResearchReportError,
    SelectedIgdbSteamPlayerFeedbackResearchReportService,
)
from game_market_intel.services.selected_igdb_steam_research_report import (
    SelectedIgdbSteamResearchReportError,
    SelectedIgdbSteamResearchReportRequest,
    SelectedIgdbSteamResearchReportService,
)
from game_market_intel.services.selected_igdb_wikidata_research_report import (
    SelectedIgdbWikidataResearchReportError,
    SelectedIgdbWikidataResearchReportRequest,
    SelectedIgdbWikidataResearchReportService,
)
from game_market_intel.services.selected_wikidata_research_report import (
    SelectedWikidataResearchReportError,
    SelectedWikidataResearchReportRequest,
    SelectedWikidataResearchReportService,
)
from game_market_intel.services.steam_browser_handoff import (
    SteamBrowserHandoffBeginRequest,
    SteamBrowserHandoffCancelRequest,
    SteamBrowserHandoffCoordinator,
    SteamBrowserHandoffError,
    SteamBrowserHandoffSubmitRequest,
    SteamBrowserResearchComposite,
    SteamBrowserSubmission,
)
from game_market_intel.sources import (
    HttpxSteamNewsClient,
    SteamNewsClient,
    SteamNewsFetchRequest,
    fetch_steam_news_candidates,
)
from game_market_intel.sources.igdb_game_profile import (
    IgdbGameProfileSourceError,
    IgdbGameProfileSourceService,
)
from game_market_intel.sources.steam_store_browser_capsule import (
    SteamBrowserPageError,
)
from game_market_intel.sources.steam_store_html import SteamStoreHtmlProjectionError
from game_market_intel.sources.steam_store_product_page import (
    SteamStoreProductPageError,
    SteamStoreProductPageService,
)
from game_market_intel.sources.steam_store_transport import (
    HttpxSteamStoreTransport,
    SteamStoreTransport,
)
from game_market_intel.sources.steam_user_reviews import (
    HttpxSteamUserReviewsTransport,
    SteamUserReviewsService,
    SteamUserReviewsTransport,
)
from game_market_intel.sources.wikidata_game_profile import (
    HttpxWikidataGameProfileClient,
    WikidataGameProfileClient,
    WikidataGameProfileSourceError,
    WikidataGameProfileSourceService,
)
from game_market_intel.storage import (
    DecisionContinuityNotFoundError,
    StorageNotFoundError,
    StorageValidationError,
    StorageVersionError,
    StorageWriteError,
)
from game_market_intel.storage.errors import AutomaticReportHistoryError

_CUSTOM_PATHS = frozenset({"/api/custom/preview", "/api/custom/run"})
_PROJECT_CREATE_PATH = "/api/projects"
_STEAM_NEWS_LOCAL_PATH = "/api/source-candidates/steam-news/fetch"
_IDENTITY_LOCAL_PATH = "/api/game-identities/resolve"
_WIKIDATA_IDENTITY_LOCAL_PATH = "/api/game-identities/wikidata/resolve"
_MULTIPART_BODY_PARSE_DETAIL = "There was an error parsing the body"
_CUSTOM_FIELDS = frozenset(
    {
        "title",
        "target_market",
        "platforms",
        "genre",
        "audience",
        "business_question",
        "competitors",
        "feedback",
    }
)


type ErrorCategory = Literal[
    "unknown_example_id",
    "analysis_failed",
    "invalid_export",
    "input_recognition",
    "input_validation",
    "upload_limit",
    "project_context",
    "provider_configuration",
    "provider_execution",
    "citation_validation",
    "persistence_root",
    "project_record",
    "report_history_input",
    "report_history_root",
    "report_history_record",
    "source_input",
    "source_timeout",
    "source_rate_limited",
    "source_upstream",
    "source_response_invalid",
    "identity_input",
    "identity_configuration",
    "identity_busy",
    "identity_authentication",
    "identity_timeout",
    "identity_rate_limited",
    "identity_upstream",
    "identity_response_invalid",
    "identity_cleanup_uncertain",
    "research_report_input",
    "research_report_busy",
    "research_report_regeneration_unavailable",
    "research_report_regeneration_intent_expired",
    "research_report_regeneration_intent_replayed",
    "research_report_regeneration_intent_stale",
    "source_identity_mismatch",
    "source_age_gate_required",
    "source_redirect_rejected",
    "source_browser_handoff_not_eligible",
    "source_browser_handoff_expired",
    "source_browser_handoff_replayed",
    "source_browser_handoff_stale",
    "source_browser_handoff_wrong_page",
    "source_age_assurance_unsupported",
    "source_unavailable",
    "source_http_status",
    "source_response_too_large",
    "source_content_type",
    "source_content_encoding",
    "source_utf8_invalid",
    "source_structure_changed",
    "source_parser_contract",
    "unknown_research_report_example_id",
    "unexpected_internal",
]


@dataclass(frozen=True)
class _UploadedBytes:
    contents: bytes
    filename: str


@dataclass(frozen=True)
class _CustomRequestFiles:
    competitor: _UploadedBytes
    feedback: _UploadedBytes


@dataclass(frozen=True)
class _ApiRequestError(Exception):
    category: ErrorCategory
    message: str
    status_code: int
    field: str | None = None


class ApiWarning(BaseModel):
    category: str
    message: str


class ApiError(BaseModel):
    category: ErrorCategory
    message: str
    field: str | None = None


class ApiEnvelope(BaseModel):
    data: Any | None = None
    warnings: list[ApiWarning] = Field(default_factory=list)
    errors: list[ApiError] = Field(default_factory=list)


def _success(data: dict[str, Any]) -> ApiEnvelope:
    return ApiEnvelope(data=data)


def _error(
    category: ErrorCategory,
    message: str,
    *,
    field: str | None = None,
) -> ApiEnvelope:
    return ApiEnvelope(
        errors=[ApiError(category=category, message=message, field=field)]
    )


def _json_response(envelope: ApiEnvelope, status_code: int) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content=envelope.model_dump(mode="json"),
    )


_RESEARCH_REPORT_ERROR_MAPPING: dict[str, tuple[ErrorCategory, int]] = {
    "input_validation": ("research_report_input", 500),
    "provider_configuration": ("provider_configuration", 503),
    "provider_execution": ("provider_execution", 502),
    "citation_validation": ("citation_validation", 500),
    "invalid_export": ("invalid_export", 500),
    "unknown_internal": ("unexpected_internal", 500),
}


def _research_report_error_response(
    error: ResearchReportPipelineError,
    *,
    unexpected_message: str = "The checked-in automatic report failed safely.",
) -> JSONResponse:
    category, status_code = _RESEARCH_REPORT_ERROR_MAPPING.get(
        error.kind,
        ("unexpected_internal", 500),
    )
    message = unexpected_message if category == "unexpected_internal" else str(error)
    return _json_response(_error(category, message), status_code=status_code)


def _example_summary(example_pack: ExamplePack) -> dict[str, str]:
    return {
        "id": example_pack.cli_id,
        "label": example_pack.label,
        "description": example_pack.description,
        "service_path": example_pack.service_path,
    }


def _invalid_export_error(message: str) -> AnalysisPipelineError:
    return AnalysisPipelineError(message, kind="invalid_export")


def _validated_export(result: AnalysisResult) -> AnalysisExport:
    try:
        payload: Any = json.loads(result.json_export)
    except (json.JSONDecodeError, TypeError):
        raise _invalid_export_error("JSON export could not be parsed.") from None
    if not isinstance(payload, dict):
        raise _invalid_export_error("JSON export is invalid; expected an object.")
    try:
        export = AnalysisExport.model_validate(payload)
    except ValidationError:
        raise _invalid_export_error("JSON export failed contract validation.") from None
    if export.markdown != result.markdown:
        raise _invalid_export_error("JSON export Markdown does not match the result.")
    return export


def _completed_run_data(result: AnalysisResult) -> dict[str, Any]:
    export = _validated_export(result)
    export_payload = export.model_dump(mode="json")
    provider_metadata = export.provider_metadata

    return {
        "rendered_markdown": export.markdown,
        "json_export": export_payload,
        "run_metadata": {
            "schema_version": export.schema_version,
            "generated_at": export_payload["generated_at"],
            "provider": provider_metadata.provider,
            "model": provider_metadata.model,
            "prompt_version": provider_metadata.prompt_version,
            "provider_mode": provider_metadata.mode,
        },
        "analysis_trace": export_payload["analysis_trace"],
        "executive_snapshot": export_payload["executive_snapshot"],
        "evidence_audit": export_payload["evidence_audit"],
        "source_register": export_payload["source_register"],
    }


def _run_data(example_pack: ExamplePack, result: AnalysisResult) -> dict[str, Any]:
    return {
        "example": _example_summary(example_pack),
        **_completed_run_data(result),
    }


def _custom_run_data(result: AnalysisResult) -> dict[str, Any]:
    return {
        "operation": "custom_run",
        **_completed_run_data(result),
    }


def _safe_upload_filename(upload: UploadFile, fallback: str) -> str:
    raw_filename = upload.filename or ""
    normalized = raw_filename.replace("\\", "/").rsplit("/", maxsplit=1)[-1]
    display_name = " ".join(normalized.split())
    return display_name or fallback


def _source_metadata_status_for_competitors(preview: CustomInputPreview) -> str:
    if preview.competitor_source_type_values_present:
        return "Present"
    if preview.competitor_source_type_column_present:
        return "Column recognized; no values supplied"
    return "Not supplied"


def _source_metadata_status_for_feedback(preview: CustomInputPreview) -> str:
    if preview.feedback_input_kind == "TXT":
        return "Not applicable for TXT input"
    if preview.feedback_source_metadata_values_present:
        return "Present"
    if preview.feedback_source_metadata_columns_recognized:
        return "Columns recognized; no values supplied"
    return "Not supplied"


def _preview_data(preview: CustomInputPreview) -> dict[str, Any]:
    context_fields = [
        {
            "label": field.label,
            "value": field.value,
            "supplied": field.supplied,
        }
        for field in preview.context_fields
    ]
    return {
        "operation": "custom_preview",
        "input_review": {
            "project_title": preview.project_title,
            "competitor": {
                "display_label": preview.competitor_display_label,
                "input_kind": preview.competitor_input_kind,
                "record_count": preview.competitor_record_count,
                "required_columns": {
                    "present": list(preview.required_competitor_columns_recognized),
                    "missing": list(preview.required_competitor_columns_missing),
                },
                "source_label_coverage": {
                    "present_count": preview.competitor_source_label_count,
                    "total_count": preview.competitor_record_count,
                },
                "source_metadata": {
                    "source_type_column_present": (
                        preview.competitor_source_type_column_present
                    ),
                    "source_type_values_present": (
                        preview.competitor_source_type_values_present
                    ),
                    "status": _source_metadata_status_for_competitors(preview),
                },
            },
            "feedback": {
                "display_label": preview.feedback_display_label,
                "input_kind": preview.feedback_input_kind,
                "record_count": preview.feedback_record_count,
                "source_label_coverage": {
                    "present_count": preview.feedback_source_label_count,
                    "total_count": preview.feedback_record_count,
                },
                "source_metadata": {
                    "columns_recognized": list(
                        preview.feedback_source_metadata_columns_recognized
                    ),
                    "values_present": preview.feedback_source_metadata_values_present,
                    "status": _source_metadata_status_for_feedback(preview),
                },
            },
            "context": {
                "fields": context_fields,
                "supplied_fields": [
                    field["label"] for field in context_fields if field["supplied"]
                ],
                "missing_fields": [
                    field["label"] for field in context_fields if not field["supplied"]
                ],
            },
        },
        "metadata": {
            "upload_lifecycle": "request_scoped",
            "analysis_executed": False,
            "provider_called": False,
            "persistence": "none",
        },
    }


async def _close_uploads(uploads: Sequence[UploadFile | None]) -> None:
    for upload in uploads:
        if upload is not None:
            with suppress(Exception):
                await upload.close()


async def _read_limited_upload(
    upload: UploadFile,
    *,
    field: Literal["competitors", "feedback"],
) -> _UploadedBytes:
    contents = await upload.read(MAX_UPLOAD_BYTES + 1)
    if len(contents) > MAX_UPLOAD_BYTES:
        label = "Competitor file" if field == "competitors" else "Feedback file"
        raise _ApiRequestError(
            "upload_limit",
            f"{label} exceeds the 1 MiB upload limit.",
            status_code=413,
            field=field,
        )
    return _UploadedBytes(
        contents=contents,
        filename=_safe_upload_filename(
            upload,
            "competitors.csv" if field == "competitors" else "player_feedback.txt",
        ),
    )


async def _read_custom_request(
    title: str | None,
    competitors: UploadFile | None,
    feedback: UploadFile | None,
) -> tuple[str, _CustomRequestFiles]:
    try:
        request_title = _require_project_title(title)
        if competitors is None:
            raise _ApiRequestError(
                "input_recognition",
                "A competitor CSV upload is required.",
                status_code=400,
                field="competitors",
            )
        if feedback is None:
            raise _ApiRequestError(
                "input_recognition",
                "A player-feedback TXT or CSV upload is required.",
                status_code=400,
                field="feedback",
            )
        competitor_upload = await _read_limited_upload(
            competitors,
            field="competitors",
        )
        feedback_upload = await _read_limited_upload(feedback, field="feedback")
        return (
            request_title,
            _CustomRequestFiles(
                competitor=competitor_upload,
                feedback=feedback_upload,
            ),
        )
    finally:
        await _close_uploads((competitors, feedback))


def _require_project_title(title: str | None) -> str:
    if title is None or not title.strip():
        raise _ApiRequestError(
            "project_context",
            "Project/game title is required for custom analysis.",
            status_code=400,
            field="title",
        )
    return title


def _api_error_from_custom_input_error(exc: CustomInputError) -> _ApiRequestError:
    return _ApiRequestError(
        exc.kind,
        exc.api_message,
        status_code=413 if exc.kind == "upload_limit" else 400,
        field=exc.field,
    )


def _api_error_from_value_error(_exc: ValueError) -> _ApiRequestError:
    return _ApiRequestError(
        "input_validation",
        "The submitted custom input could not be validated.",
        status_code=400,
    )


def _api_error_from_validation_error(_exc: ValidationError) -> _ApiRequestError:
    return _ApiRequestError(
        "input_validation",
        "The submitted custom input could not be validated.",
        status_code=400,
    )


def _api_error_from_pipeline_error(exc: AnalysisPipelineError) -> _ApiRequestError:
    if exc.kind == "input_validation":
        return _ApiRequestError(
            "input_validation",
            exc.api_message or "The supplied custom input could not be analyzed.",
            status_code=400,
        )
    if exc.kind == "provider_configuration":
        return _ApiRequestError(
            "provider_configuration",
            (
                "The configured provider is unavailable. Check server-side "
                "provider settings and rerun."
            ),
            status_code=500,
        )
    if exc.kind == "provider_execution":
        return _ApiRequestError(
            "provider_execution",
            "The configured provider could not complete the competitor summary step.",
            status_code=502,
        )
    if exc.kind == "citation_validation":
        return _ApiRequestError(
            "citation_validation",
            "Citation validation failed; report and export output were not returned.",
            status_code=500,
        )
    if exc.kind == "invalid_export":
        return _ApiRequestError(
            "invalid_export",
            "The analysis completed but returned an invalid export.",
            status_code=500,
        )
    return _ApiRequestError(
        "unexpected_internal",
        "The local backend wrapper encountered an unexpected error.",
        status_code=500,
    )


def _framework_upload_field(exc: RequestValidationError) -> str | None:
    fields: set[str] = set()
    for error in exc.errors():
        location = error.get("loc")
        if not isinstance(location, tuple):
            continue
        fields.update(
            part
            for part in location
            if isinstance(part, str) and part in _CUSTOM_FIELDS
        )
    for field in ("competitors", "feedback"):
        if field in fields:
            return field
    return None


def _api_request_error_response(error: _ApiRequestError) -> JSONResponse:
    return _json_response(
        _error(error.category, error.message, field=error.field),
        status_code=error.status_code,
    )


def _configured_project_service(settings: AppSettings) -> ProjectPersistenceService:
    if settings.project_storage_root is None:
        raise _ApiRequestError(
            category="persistence_root",
            message=(
                "Project Records requires restarting the local backend with an "
                "explicit project storage root."
            ),
            status_code=503,
        )
    return ProjectPersistenceService(settings.project_storage_root)


def _project_record_error_response(
    error: StorageNotFoundError
    | StorageValidationError
    | StorageVersionError
    | StorageWriteError,
    *,
    action: Literal["read", "create", "delete"] = "read",
    field: str | None = None,
) -> JSONResponse:
    if isinstance(error, DecisionContinuityNotFoundError):
        message = "No saved decision context is available for this run."
        status_code = 404
    elif isinstance(error, StorageNotFoundError):
        message = "The requested project record was not found."
        status_code = 404
    elif isinstance(error, StorageWriteError):
        message = (
            "The project record could not be saved safely."
            if action == "create"
            else "The project record could not be deleted safely."
        )
        status_code = 500
    else:
        message = "The requested project record is invalid or unsupported."
        status_code = 422
    return _json_response(
        _error("project_record", message, field=field),
        status_code=status_code,
    )


def _configured_identity_credentials(
    settings: AppSettings,
) -> IdentityCredentials | None:
    if settings.igdb_client_id is None or settings.igdb_client_secret is None:
        return None
    return IdentityCredentials(
        client_id=settings.igdb_client_id,
        client_secret=settings.igdb_client_secret.get_secret_value(),
    )


def _identity_error_response(error: IdentityServiceError) -> JSONResponse:
    return _json_response(
        _error(
            cast(ErrorCategory, error.category),
            error.message,
            field=error.field,
        ),
        status_code=error.status_code,
    )


def _identity_result_response(result: IdentityServiceResult) -> JSONResponse:
    envelope = ApiEnvelope(
        data=result.data,
        warnings=[
            ApiWarning(category=warning.category, message=warning.message)
            for warning in result.warnings
        ],
    )
    try:
        response_bytes = len(envelope.model_dump_json().encode("utf-8", "strict"))
    except (TypeError, ValueError, UnicodeError):
        response_bytes = MAX_PROJECTED_RESPONSE_BYTES + 1
    if response_bytes > MAX_PROJECTED_RESPONSE_BYTES:
        return _json_response(
            _error(
                "identity_response_invalid",
                "The projected identity response exceeded its bounded size.",
            ),
            status_code=502,
        )
    return _json_response(envelope, status_code=200)


def _wikidata_identity_error_response(
    error: WikidataIdentityServiceError,
) -> JSONResponse:
    return _json_response(
        _error(
            cast(ErrorCategory, error.category),
            error.message,
            field=error.field,
        ),
        status_code=error.status_code,
    )


def _wikidata_identity_result_response(
    result: WikidataIdentityServiceResult,
) -> JSONResponse:
    envelope = ApiEnvelope(
        data=result.data,
        warnings=[
            ApiWarning(category=warning.category, message=warning.message)
            for warning in result.warnings
        ],
    )
    try:
        response_bytes = len(envelope.model_dump_json().encode("utf-8", "strict"))
    except (TypeError, ValueError, UnicodeError):
        response_bytes = MAX_WIKIDATA_RESPONSE_BYTES + 1
    if response_bytes > MAX_WIKIDATA_RESPONSE_BYTES:
        return _json_response(
            _error(
                "identity_response_invalid",
                "The projected Wikidata identity response exceeded its bounded size.",
            ),
            status_code=502,
        )
    return _json_response(envelope, status_code=200)


def _game_identity_match_error_response(
    error: GameIdentityMatchServiceError,
) -> JSONResponse:
    return _json_response(
        _error(
            cast(ErrorCategory, error.category),
            error.message,
            field=error.field,
        ),
        status_code=error.status_code,
    )


def _game_identity_match_result_response(
    result: GameIdentityMatchServiceResult,
) -> JSONResponse:
    envelope = ApiEnvelope(
        data=result.data,
        warnings=[
            ApiWarning(category=warning.category, message=warning.message)
            for warning in result.warnings
        ],
    )
    try:
        response_bytes = len(envelope.model_dump_json().encode("utf-8", "strict"))
    except (TypeError, ValueError, UnicodeError):
        response_bytes = MAX_GAME_IDENTITY_MATCH_RESPONSE_BYTES + 1
    if response_bytes > MAX_GAME_IDENTITY_MATCH_RESPONSE_BYTES:
        return _json_response(
            _error(
                "identity_response_invalid",
                "The provider-neutral identity response exceeded its bounded size.",
            ),
            status_code=502,
        )
    return _json_response(envelope, status_code=200)


def create_app(
    settings: AppSettings | None = None,
    *,
    steam_news_client: SteamNewsClient | None = None,
    steam_news_clock: Callable[[], datetime] | None = None,
    identity_transport: IdentityTransport | None = None,
    identity_service: IdentityResolverService | None = None,
    wikidata_identity_client: WikidataIdentityClient | None = None,
    wikidata_identity_service: WikidataIdentityService | None = None,
    game_identity_match_service: GameIdentityMatchService | None = None,
    research_report_runner: Callable[[str], ResearchReportResult] | None = None,
    selected_igdb_report_service: SelectedIgdbResearchReportService | None = None,
    wikidata_game_profile_client: WikidataGameProfileClient | None = None,
    selected_wikidata_report_service: (
        SelectedWikidataResearchReportService | None
    ) = None,
    selected_igdb_wikidata_report_service: (
        SelectedIgdbWikidataResearchReportService | None
    ) = None,
    steam_store_transport: SteamStoreTransport | None = None,
    selected_igdb_steam_report_service: (
        SelectedIgdbSteamResearchReportService | None
    ) = None,
    steam_browser_handoff_coordinator: SteamBrowserHandoffCoordinator | None = None,
    selected_igdb_steam_browser_report_service: (
        SelectedIgdbSteamBrowserResearchReportService | None
    ) = None,
    steam_user_reviews_transport: SteamUserReviewsTransport | None = None,
    selected_igdb_steam_player_feedback_report_service: (
        SelectedIgdbSteamPlayerFeedbackResearchReportService | None
    ) = None,
    steam_player_feedback_handoff_coordinator: (
        SteamBrowserHandoffCoordinator | None
    ) = None,
    selected_igdb_steam_player_feedback_browser_report_service: (
        SelectedIgdbSteamPlayerFeedbackBrowserResearchReportService | None
    ) = None,
    report_history_service: AutomaticReportHistoryService | None = None,
    report_regeneration_intent_coordinator: RegenerationIntentCoordinator | None = None,
    report_regeneration_browser_context_coordinator: (
        RegenerationBrowserContextCoordinator | None
    ) = None,
    regeneration_steam_browser_handoff_coordinator: (
        SteamBrowserHandoffCoordinator | None
    ) = None,
    regeneration_player_feedback_handoff_coordinator: (
        SteamBrowserHandoffCoordinator | None
    ) = None,
    selected_igdb_steam_regeneration_report_service: (
        SelectedIgdbSteamResearchReportService | None
    ) = None,
    selected_igdb_steam_regeneration_browser_report_service: (
        SelectedIgdbSteamBrowserResearchReportService | None
    ) = None,
    selected_igdb_steam_player_feedback_regeneration_report_service: (
        SelectedIgdbSteamPlayerFeedbackResearchReportService | None
    ) = None,
    selected_igdb_steam_player_feedback_regeneration_browser_report_service: (
        SelectedIgdbSteamPlayerFeedbackBrowserResearchReportService | None
    ) = None,
) -> FastAPI:
    """Create the local backend wrapper without requiring credentials."""

    runtime_settings = settings or load_settings(env_file=None)
    resolved_report_history_service = report_history_service

    def resolve_report_history_service() -> AutomaticReportHistoryService | None:
        nonlocal resolved_report_history_service
        if (
            resolved_report_history_service is None
            and runtime_settings.report_history_root is not None
        ):
            resolved_report_history_service = AutomaticReportHistoryService(
                runtime_settings.report_history_root
            )
        return resolved_report_history_service

    resolved_research_report_runner = research_report_runner or (
        lambda example_id: run_research_report_example(
            example_id,
            settings=runtime_settings,
        )
    )
    resolved_identity_service = identity_service or IdentityResolverService(
        identity_transport or HttpxIgdbIdentityTransport(),
        _configured_identity_credentials(runtime_settings),
    )
    resolved_wikidata_identity_service = (
        wikidata_identity_service
        or WikidataIdentityService(
            wikidata_identity_client or HttpxWikidataIdentityClient()
        )
    )
    resolved_game_identity_match_service = (
        game_identity_match_service
        or GameIdentityMatchService(
            resolved_identity_service,
            resolved_wikidata_identity_service,
        )
    )
    resolved_igdb_profile_source_service: IgdbGameProfileSourceService | None = None

    def resolve_igdb_profile_source_service() -> IgdbGameProfileSourceService:
        nonlocal resolved_igdb_profile_source_service
        if resolved_igdb_profile_source_service is None:
            resolved_igdb_profile_source_service = IgdbGameProfileSourceService(
                identity_transport or HttpxIgdbIdentityTransport(),
                _configured_identity_credentials(runtime_settings),
            )
        return resolved_igdb_profile_source_service

    resolved_selected_igdb_report_service = (
        selected_igdb_report_service
        or SelectedIgdbResearchReportService(
            resolve_igdb_profile_source_service(),
            runtime_settings,
        )
    )
    resolved_wikidata_profile_source_service: (
        WikidataGameProfileSourceService | None
    ) = None

    def resolve_wikidata_profile_source_service() -> WikidataGameProfileSourceService:
        nonlocal resolved_wikidata_profile_source_service
        if resolved_wikidata_profile_source_service is None:
            resolved_wikidata_profile_source_service = WikidataGameProfileSourceService(
                wikidata_game_profile_client or HttpxWikidataGameProfileClient()
            )
        return resolved_wikidata_profile_source_service

    resolved_selected_wikidata_report_service = (
        selected_wikidata_report_service
        or SelectedWikidataResearchReportService(
            resolve_wikidata_profile_source_service(),
            runtime_settings,
        )
    )
    resolved_selected_igdb_wikidata_report_service = (
        selected_igdb_wikidata_report_service
    )

    def resolve_selected_igdb_wikidata_report_service() -> (
        SelectedIgdbWikidataResearchReportService
    ):
        nonlocal resolved_selected_igdb_wikidata_report_service
        if resolved_selected_igdb_wikidata_report_service is None:
            resolved_selected_igdb_wikidata_report_service = (
                SelectedIgdbWikidataResearchReportService(
                    resolve_igdb_profile_source_service(),
                    resolve_wikidata_profile_source_service(),
                    runtime_settings,
                )
            )
        return resolved_selected_igdb_wikidata_report_service

    resolved_steam_browser_handoff_coordinator = steam_browser_handoff_coordinator or (
        selected_igdb_steam_report_service.handoff_coordinator
        if selected_igdb_steam_report_service is not None
        else SteamBrowserHandoffCoordinator()
    )
    resolved_selected_igdb_steam_report_service = (
        selected_igdb_steam_report_service
        or SelectedIgdbSteamResearchReportService(
            resolve_igdb_profile_source_service(),
            SteamStoreProductPageService(
                steam_store_transport or HttpxSteamStoreTransport()
            ),
            runtime_settings,
            handoff_coordinator=resolved_steam_browser_handoff_coordinator,
        )
    )
    resolved_selected_igdb_steam_browser_report_service = (
        selected_igdb_steam_browser_report_service
        or SelectedIgdbSteamBrowserResearchReportService(
            resolve_igdb_profile_source_service(),
            resolved_steam_browser_handoff_coordinator,
            resolved_selected_igdb_steam_report_service.preflight_providers,
            resolved_selected_igdb_steam_report_service.run_guard,
        )
    )
    resolved_steam_player_feedback_handoff_coordinator = (
        steam_player_feedback_handoff_coordinator
        or (
            selected_igdb_steam_player_feedback_report_service.handoff_coordinator
            if selected_igdb_steam_player_feedback_report_service is not None
            else SteamBrowserHandoffCoordinator()
        )
    )
    resolved_selected_igdb_steam_player_feedback_report_service = (
        selected_igdb_steam_player_feedback_report_service
    )
    resolved_selected_igdb_steam_player_feedback_browser_report_service = (
        selected_igdb_steam_player_feedback_browser_report_service
    )

    def resolve_player_feedback_report_service() -> (
        SelectedIgdbSteamPlayerFeedbackResearchReportService
    ):
        nonlocal resolved_selected_igdb_steam_player_feedback_report_service
        if resolved_selected_igdb_steam_player_feedback_report_service is None:
            resolved_selected_igdb_steam_player_feedback_report_service = (
                SelectedIgdbSteamPlayerFeedbackResearchReportService(
                    resolve_igdb_profile_source_service(),
                    SteamStoreProductPageService(
                        steam_store_transport or HttpxSteamStoreTransport()
                    ),
                    SteamUserReviewsService(
                        steam_user_reviews_transport or HttpxSteamUserReviewsTransport()
                    ),
                    runtime_settings,
                    handoff_coordinator=(
                        resolved_steam_player_feedback_handoff_coordinator
                    ),
                    run_guard=resolved_selected_igdb_steam_report_service.run_guard,
                )
            )
        return resolved_selected_igdb_steam_player_feedback_report_service

    def resolve_player_feedback_browser_report_service() -> (
        SelectedIgdbSteamPlayerFeedbackBrowserResearchReportService
    ):
        nonlocal resolved_selected_igdb_steam_player_feedback_browser_report_service
        if resolved_selected_igdb_steam_player_feedback_browser_report_service is None:
            resolved_selected_igdb_steam_player_feedback_browser_report_service = (
                SelectedIgdbSteamPlayerFeedbackBrowserResearchReportService(
                    resolve_igdb_profile_source_service(),
                    resolved_steam_player_feedback_handoff_coordinator,
                    resolve_player_feedback_report_service(),
                    resolved_selected_igdb_steam_report_service.run_guard,
                )
            )
        return resolved_selected_igdb_steam_player_feedback_browser_report_service

    resolved_report_regeneration_intent_coordinator = (
        report_regeneration_intent_coordinator or RegenerationIntentCoordinator()
    )
    resolved_report_regeneration_browser_context_coordinator = (
        report_regeneration_browser_context_coordinator
        or RegenerationBrowserContextCoordinator()
    )
    resolved_regeneration_steam_handoff_coordinator = (
        regeneration_steam_browser_handoff_coordinator
        or SteamBrowserHandoffCoordinator()
    )
    resolved_regeneration_player_feedback_handoff_coordinator = (
        regeneration_player_feedback_handoff_coordinator
        or SteamBrowserHandoffCoordinator()
    )
    resolved_steam_regeneration_report_service = (
        selected_igdb_steam_regeneration_report_service
    )

    def resolve_steam_regeneration_report_service() -> (
        SelectedIgdbSteamResearchReportService
    ):
        nonlocal resolved_steam_regeneration_report_service
        if resolved_steam_regeneration_report_service is None:
            resolved_steam_regeneration_report_service = (
                SelectedIgdbSteamResearchReportService(
                    resolve_igdb_profile_source_service(),
                    SteamStoreProductPageService(
                        steam_store_transport or HttpxSteamStoreTransport()
                    ),
                    runtime_settings,
                    handoff_coordinator=resolved_regeneration_steam_handoff_coordinator,
                    run_guard=resolved_selected_igdb_steam_report_service.run_guard,
                )
            )
        return resolved_steam_regeneration_report_service

    resolved_steam_regeneration_browser_report_service = (
        selected_igdb_steam_regeneration_browser_report_service
    )

    def resolve_steam_regeneration_browser_report_service() -> (
        SelectedIgdbSteamBrowserResearchReportService
    ):
        nonlocal resolved_steam_regeneration_browser_report_service
        if resolved_steam_regeneration_browser_report_service is None:
            profile_service = resolve_steam_regeneration_report_service()
            resolved_steam_regeneration_browser_report_service = (
                SelectedIgdbSteamBrowserResearchReportService(
                    resolve_igdb_profile_source_service(),
                    resolved_regeneration_steam_handoff_coordinator,
                    profile_service.preflight_providers,
                    resolved_selected_igdb_steam_report_service.run_guard,
                )
            )
        return resolved_steam_regeneration_browser_report_service

    resolved_feedback_regeneration_report_service = (
        selected_igdb_steam_player_feedback_regeneration_report_service
    )

    def resolve_feedback_regeneration_report_service() -> (
        SelectedIgdbSteamPlayerFeedbackResearchReportService
    ):
        nonlocal resolved_feedback_regeneration_report_service
        if resolved_feedback_regeneration_report_service is None:
            resolved_feedback_regeneration_report_service = (
                SelectedIgdbSteamPlayerFeedbackResearchReportService(
                    resolve_igdb_profile_source_service(),
                    SteamStoreProductPageService(
                        steam_store_transport or HttpxSteamStoreTransport()
                    ),
                    SteamUserReviewsService(
                        steam_user_reviews_transport or HttpxSteamUserReviewsTransport()
                    ),
                    runtime_settings,
                    handoff_coordinator=(
                        resolved_regeneration_player_feedback_handoff_coordinator
                    ),
                    run_guard=resolved_selected_igdb_steam_report_service.run_guard,
                )
            )
        return resolved_feedback_regeneration_report_service

    resolved_feedback_regeneration_browser_report_service = (
        selected_igdb_steam_player_feedback_regeneration_browser_report_service
    )

    def resolve_feedback_regeneration_browser_report_service() -> (
        SelectedIgdbSteamPlayerFeedbackBrowserResearchReportService
    ):
        nonlocal resolved_feedback_regeneration_browser_report_service
        if resolved_feedback_regeneration_browser_report_service is None:
            resolved_feedback_regeneration_browser_report_service = (
                SelectedIgdbSteamPlayerFeedbackBrowserResearchReportService(
                    resolve_igdb_profile_source_service(),
                    resolved_regeneration_player_feedback_handoff_coordinator,
                    resolve_feedback_regeneration_report_service(),
                    resolved_selected_igdb_steam_report_service.run_guard,
                )
            )
        return resolved_feedback_regeneration_browser_report_service

    backend = FastAPI(
        title="Game Market Intelligence Agent Local Backend",
        version="0.1.0",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )

    def captured_report_response(
        data: dict[str, Any],
        *,
        regeneration_descriptor: AutomaticReportRegenerationDescriptor,
        response_too_large_message: str,
        warnings: Sequence[ApiWarning] = (),
        lineage: AutomaticReportHistoryLineageRequest = (
            AutomaticReportHistoryLineageRequest(
                refinement_kind="initial",
                parent_report_id=None,
                refinement_note=None,
            )
        ),
    ) -> JSONResponse:
        existing_warnings = tuple(
            warning.model_dump(mode="json") for warning in warnings
        )
        try:
            outcome = capture_successful_automatic_report(
                data,
                existing_warnings=existing_warnings,
                regeneration_descriptor=regeneration_descriptor,
                lineage=lineage,
                service=resolve_report_history_service(),
                response_byte_limit=MAX_RESEARCH_REPORT_API_RESPONSE_BYTES,
            )
        except AutomaticReportHistoryEnvelopeSizeError:
            return _json_response(
                _error("invalid_export", response_too_large_message),
                status_code=500,
            )
        projected_warnings = list(warnings)
        if outcome.warning is not None:
            projected_warnings.append(ApiWarning(**outcome.warning.public_dict()))
        return _json_response(
            ApiEnvelope(data=outcome.data, warnings=projected_warnings),
            status_code=200,
        )

    async def history_request_input_error(
        request: Request,
        *,
        report_id: str | None = None,
    ) -> JSONResponse | None:
        if report_id is not None and not is_valid_report_id(report_id):
            return _json_response(
                _error(
                    "report_history_input",
                    "The automatic-report history ID is invalid.",
                    field="report_id",
                ),
                status_code=400,
            )
        if request.query_params:
            return _json_response(
                _error(
                    "report_history_input",
                    "Automatic-report history operations accept no query parameters.",
                ),
                status_code=400,
            )
        if request.headers.get("content-type") is not None:
            return _json_response(
                _error(
                    "report_history_input",
                    "Automatic-report history operations accept no request body.",
                ),
                status_code=400,
            )
        async for chunk in request.stream():
            if chunk:
                return _json_response(
                    _error(
                        "report_history_input",
                        "Automatic-report history operations accept no request body.",
                    ),
                    status_code=400,
                )
        return None

    def required_report_history_service() -> AutomaticReportHistoryService:
        service = resolve_report_history_service()
        if service is None:
            raise _ApiRequestError(
                category="report_history_root",
                message=(
                    "Automatic report history requires restarting the local backend "
                    "with an explicit report history root."
                ),
                status_code=503,
            )
        return service

    def history_success_response(
        data: dict[str, Any], *, response_byte_limit: int
    ) -> JSONResponse:
        envelope = _success(data)
        try:
            response_bytes = len(envelope.model_dump_json().encode("utf-8", "strict"))
        except (TypeError, ValueError, UnicodeError):
            response_bytes = response_byte_limit + 1
        if response_bytes > response_byte_limit:
            return _json_response(
                _error(
                    "report_history_record",
                    "Automatic-report history could not be read safely.",
                ),
                status_code=409,
            )
        return _json_response(envelope, status_code=200)

    def history_error_response(
        error: AutomaticReportHistoryError,
        *,
        action: Literal["list", "read", "delete"],
    ) -> JSONResponse:
        projected = project_history_api_error(error, action=action)
        return _json_response(
            _error(
                projected.category,
                projected.message,
                field=projected.field,
            ),
            status_code=projected.status_code,
        )

    def regeneration_binding(
        context: AutomaticReportRegenerationContext,
    ) -> RegenerationIntentBinding:
        try:
            request_from_regeneration_descriptor(context.regeneration_descriptor)
            execution_kind, browser_capability = execution_kind_for_operation(
                context.operation
            )
        except (ReportRegenerationDescriptorError, ValidationError) as exc:
            raise ReportRegenerationIntentError(
                "research_report_regeneration_unavailable",
                "Same-scope regeneration is unavailable for this report.",
            ) from exc
        if (
            context.regeneration_descriptor.operation != context.operation
            or context.regeneration_descriptor.report_family != context.report_family
        ):
            raise ReportRegenerationIntentError(
                "research_report_regeneration_unavailable",
                "Same-scope regeneration is unavailable for this report.",
            )
        return RegenerationIntentBinding(
            parent_report_id=context.report.report_id,
            research_object_id=context.report.research_object_id,
            research_object_title=context.report.research_object_title,
            generation_operation=context.operation,
            report_family=context.report_family,
            regeneration_descriptor=context.regeneration_descriptor,
            scope_sha256=context.scope_sha256,
            execution_kind=execution_kind,
            browser_capability=browser_capability,
        )

    def revalidate_regeneration_binding(
        expected: RegenerationIntentBinding,
    ) -> RegenerationIntentBinding:
        service = resolve_report_history_service()
        if service is None:
            raise ReportRegenerationIntentError(
                "research_report_regeneration_intent_stale",
                "The same-scope regeneration intent is unavailable or stale.",
            )
        try:
            current = regeneration_binding(
                service.read_regeneration_context(expected.parent_report_id)
            )
        except (
            AutomaticReportHistoryError,
            ReportRegenerationDescriptorError,
            ReportRegenerationIntentError,
            ValidationError,
        ):
            raise ReportRegenerationIntentError(
                "research_report_regeneration_intent_stale",
                "The same-scope regeneration intent is unavailable or stale.",
            ) from None
        if current != expected:
            raise ReportRegenerationIntentError(
                "research_report_regeneration_intent_stale",
                "The same-scope regeneration intent is unavailable or stale.",
            )
        return current

    def regeneration_error_response(
        error: ReportRegenerationIntentError,
    ) -> JSONResponse:
        return _json_response(
            _error(cast(ErrorCategory, error.category), error.message),
            status_code=error.status_code,
        )

    def regeneration_lineage(
        binding: RegenerationIntentBinding,
    ) -> AutomaticReportHistoryLineageRequest:
        return AutomaticReportHistoryLineageRequest(
            refinement_kind="rerun_same_scope",
            parent_report_id=binding.parent_report_id,
            refinement_note=None,
        )

    @backend.middleware("http")
    async def _volatile_operations_no_store(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        response = await call_next(request)
        if (
            request.url.path
            in {
                _STEAM_NEWS_LOCAL_PATH,
                _IDENTITY_LOCAL_PATH,
                _WIKIDATA_IDENTITY_LOCAL_PATH,
                GAME_IDENTITY_MATCH_RESOLVE_PATH,
                RESEARCH_REPORT_EXAMPLES_PATH,
                IGDB_GAME_PROFILE_REPORT_PATH,
                WIKIDATA_GAME_PROFILE_REPORT_PATH,
                IGDB_WIKIDATA_GAME_PROFILE_REPORT_PATH,
                IGDB_STEAM_STORE_REPORT_PATH,
                IGDB_STEAM_STORE_USER_PAGE_PATH,
                IGDB_STEAM_PLAYER_FEEDBACK_REPORT_PATH,
                IGDB_STEAM_PLAYER_FEEDBACK_USER_PAGE_PATH,
                REPORT_REGENERATION_DIRECT_RUN_PATH,
                REPORT_REGENERATION_STEAM_STORE_USER_PAGE_PATH,
                REPORT_REGENERATION_PLAYER_FEEDBACK_USER_PAGE_PATH,
            }
            or request.url.path == REPORT_HISTORY_PATH
            or request.url.path.startswith(f"{REPORT_HISTORY_PATH}/")
            or (
                request.url.path.startswith(f"{RESEARCH_REPORT_EXAMPLES_PATH}/")
                and request.url.path.endswith("/run")
            )
        ):
            response.headers["Cache-Control"] = "no-store"
        return response

    @backend.exception_handler(RequestValidationError)
    async def _request_validation_error_handler(
        request: Request,
        exc: RequestValidationError,
    ) -> Response:
        if request.method == "POST" and request.url.path in {
            IGDB_GAME_PROFILE_REPORT_PATH,
            WIKIDATA_GAME_PROFILE_REPORT_PATH,
            IGDB_WIKIDATA_GAME_PROFILE_REPORT_PATH,
            IGDB_STEAM_STORE_REPORT_PATH,
            IGDB_STEAM_PLAYER_FEEDBACK_REPORT_PATH,
        }:
            return _json_response(
                _error(
                    "research_report_input",
                    "The selected-game automatic-report request failed its strict "
                    "input contract.",
                ),
                status_code=400,
            )
        if request.method == "POST" and request.url.path in {
            _IDENTITY_LOCAL_PATH,
            _WIKIDATA_IDENTITY_LOCAL_PATH,
            GAME_IDENTITY_MATCH_RESOLVE_PATH,
        }:
            return _json_response(
                _error(
                    "identity_input",
                    "The game identity request failed its strict input contract.",
                ),
                status_code=400,
            )
        if request.method == "POST" and request.url.path == _STEAM_NEWS_LOCAL_PATH:
            return _json_response(
                _error(
                    "source_input",
                    "The Steam News request must contain 1 to 5 unique uint32 AppIDs.",
                    field="app_ids",
                ),
                status_code=400,
            )
        if request.method == "POST" and request.url.path == _PROJECT_CREATE_PATH:
            return _json_response(
                _error(
                    "project_record",
                    "The project capture request could not be validated.",
                ),
                status_code=422,
            )
        if request.method != "POST" or request.url.path not in _CUSTOM_PATHS:
            return await request_validation_exception_handler(request, exc)
        field = _framework_upload_field(exc)
        if field is not None:
            label = "competitors" if field == "competitors" else "feedback"
            return _json_response(
                _error(
                    "input_recognition",
                    f"The {label} field must be a file upload.",
                    field=field,
                ),
                status_code=400,
            )
        return _json_response(
            _error(
                "input_validation",
                "The submitted custom request could not be validated.",
            ),
            status_code=400,
        )

    @backend.exception_handler(StarletteHTTPException)
    async def _http_error_handler(
        request: Request,
        exc: StarletteHTTPException,
    ) -> Response:
        if (
            request.method == "POST"
            and request.url.path in _CUSTOM_PATHS
            and exc.status_code == 400
            and exc.detail == _MULTIPART_BODY_PARSE_DETAIL
        ):
            return _json_response(
                _error(
                    "input_validation",
                    "The submitted multipart request could not be parsed.",
                ),
                status_code=400,
            )
        return await http_exception_handler(request, exc)

    @backend.exception_handler(Exception)
    async def _unexpected_error_handler(
        _request: Request,
        _exc: Exception,
    ) -> JSONResponse:
        return _json_response(
            _error(
                "unexpected_internal",
                "The local backend wrapper encountered an unexpected error.",
            ),
            status_code=500,
        )

    @backend.get("/api/health", response_model=ApiEnvelope)
    def health() -> ApiEnvelope:
        return _success(
            {
                "status": "ok",
                "runtime": "local-only",
                "capabilities": [
                    "examples_catalogue",
                    "example_run",
                    "custom_preview",
                    "custom_run",
                    "steam_news_candidate_fetch",
                    "game_identity_resolve",
                    "wikidata_identity_resolve",
                    "game_identity_match_resolve",
                    "project_create",
                    "project_list",
                    "project_show",
                    "project_decision_context_read",
                    "project_delete",
                    "research_report_example_catalogue",
                    "research_report_example_run",
                    "research_report_igdb_game_profile_run",
                    "research_report_wikidata_game_profile_run",
                    "research_report_igdb_wikidata_game_profile_run",
                    "research_report_igdb_steam_store_profile_run",
                    "research_report_igdb_steam_store_browser_page_handoff",
                    "research_report_igdb_steam_store_player_feedback_run",
                    "research_report_igdb_steam_store_player_feedback_browser_page_handoff",
                    "research_report_history_capture",
                    "research_report_history_list",
                    "research_report_history_read",
                    "research_report_history_delete",
                    "research_report_regeneration_intent_create",
                    "research_report_regeneration_direct_run",
                    "research_report_regeneration_steam_store_browser_rehandoff",
                    "research_report_regeneration_player_feedback_browser_rehandoff",
                ],
            }
        )

    @backend.get("/api/examples", response_model=ApiEnvelope)
    def list_examples() -> ApiEnvelope:
        return _success(
            {
                "examples": [
                    _example_summary(example_pack) for example_pack in EXAMPLE_PACKS
                ]
            }
        )

    @backend.get(RESEARCH_REPORT_EXAMPLES_PATH, response_model=ApiEnvelope)
    def list_research_report_examples(
        http_request: Request,
    ) -> JSONResponse | ApiEnvelope:
        if http_request.query_params:
            return _json_response(
                _error(
                    "research_report_input",
                    (
                        "Unexpected query parameters are not allowed for the "
                        "checked-in automatic-report catalogue."
                    ),
                ),
                status_code=400,
            )
        return _success(research_report_example_catalogue_data())

    @backend.post(RESEARCH_REPORT_EXAMPLE_RUN_PATH, response_model=ApiEnvelope)
    async def run_checked_in_research_report_example(
        example_id: str,
        http_request: Request,
    ) -> JSONResponse | ApiEnvelope:
        if http_request.query_params or await http_request.body():
            return _json_response(
                _error(
                    "research_report_input",
                    (
                        "The checked-in automatic-report run accepts no query "
                        "parameters or request body."
                    ),
                ),
                status_code=400,
            )
        example = find_research_report_example(example_id)
        if example is None:
            return _json_response(
                _error(
                    "unknown_research_report_example_id",
                    "Unknown checked-in automatic-report example ID.",
                    field="example_id",
                ),
                status_code=404,
            )
        try:
            result = resolved_research_report_runner(example_id)
            data = research_report_example_run_data(example, result)
        except ResearchReportPipelineError as exc:
            return _research_report_error_response(exc)
        if (
            projected_success_envelope_size(data)
            > MAX_RESEARCH_REPORT_API_RESPONSE_BYTES
        ):
            return _json_response(
                _error(
                    "invalid_export",
                    "The automatic-report response exceeded its bounded size.",
                ),
                status_code=500,
            )
        return _success(data)

    @backend.post(IGDB_GAME_PROFILE_REPORT_PATH, response_model=ApiEnvelope)
    async def run_selected_igdb_game_profile_report(
        report_request: SelectedIgdbResearchReportRequest,
        http_request: Request,
    ) -> JSONResponse | ApiEnvelope:
        if http_request.query_params:
            return _json_response(
                _error(
                    "research_report_input",
                    "Unexpected query parameters are not allowed for the selected-game "
                    "automatic report.",
                ),
                status_code=400,
            )
        regeneration_descriptor = build_igdb_game_profile_descriptor(report_request)
        try:
            result = await resolved_selected_igdb_report_service.run(report_request)
            data = selected_igdb_research_report_run_data(report_request, result)
        except SelectedIgdbResearchReportError as exc:
            return _json_response(
                _error(exc.category, exc.message, field=exc.field),
                status_code=exc.status_code,
            )
        except IgdbGameProfileSourceError as exc:
            return _json_response(
                _error(cast(ErrorCategory, exc.category), exc.message),
                status_code=exc.status_code,
            )
        except ResearchReportPipelineError as exc:
            return _research_report_error_response(
                exc,
                unexpected_message=(
                    "The selected-game automatic report failed safely."
                ),
            )
        return captured_report_response(
            data,
            regeneration_descriptor=regeneration_descriptor,
            response_too_large_message=(
                "The selected-game automatic-report response exceeded its bounded size."
            ),
        )

    @backend.post(WIKIDATA_GAME_PROFILE_REPORT_PATH, response_model=ApiEnvelope)
    async def run_selected_wikidata_game_profile_report(
        report_request: SelectedWikidataResearchReportRequest,
        http_request: Request,
    ) -> JSONResponse | ApiEnvelope:
        if http_request.query_params:
            return _json_response(
                _error(
                    "research_report_input",
                    "Unexpected query parameters are not allowed for the exact-QID "
                    "Wikidata automatic report.",
                ),
                status_code=400,
            )
        regeneration_descriptor = build_wikidata_game_profile_descriptor(report_request)
        try:
            result = await resolved_selected_wikidata_report_service.run(report_request)
            data = selected_wikidata_research_report_run_data(report_request, result)
        except SelectedWikidataResearchReportError as exc:
            return _json_response(
                _error(exc.category, exc.message, field=exc.field),
                status_code=exc.status_code,
            )
        except WikidataGameProfileSourceError as exc:
            return _json_response(
                _error(cast(ErrorCategory, exc.category), exc.message),
                status_code=exc.status_code,
            )
        except ResearchReportPipelineError as exc:
            return _research_report_error_response(
                exc,
                unexpected_message=(
                    "The exact-QID Wikidata automatic report failed safely."
                ),
            )
        return captured_report_response(
            data,
            regeneration_descriptor=regeneration_descriptor,
            response_too_large_message=(
                "The exact-QID Wikidata automatic-report response exceeded its "
                "bounded size."
            ),
        )

    @backend.post(
        IGDB_WIKIDATA_GAME_PROFILE_REPORT_PATH,
        response_model=ApiEnvelope,
    )
    async def run_selected_igdb_wikidata_game_profile_report(
        report_request: SelectedIgdbWikidataResearchReportRequest,
        http_request: Request,
    ) -> JSONResponse:
        if http_request.query_params:
            return _json_response(
                _error(
                    "research_report_input",
                    "Unexpected query parameters are not allowed for the combined "
                    "exact-source automatic report.",
                ),
                status_code=400,
            )
        regeneration_descriptor = build_igdb_wikidata_game_profile_descriptor(
            report_request
        )
        try:
            result = await resolve_selected_igdb_wikidata_report_service().run(
                report_request
            )
            data = selected_igdb_wikidata_research_report_run_data(
                report_request, result
            )
        except SelectedIgdbWikidataResearchReportError as exc:
            return _json_response(
                _error(
                    cast(ErrorCategory, exc.category),
                    exc.message,
                    field=exc.field,
                ),
                status_code=exc.status_code,
            )
        except ResearchReportPipelineError as exc:
            return _research_report_error_response(
                exc,
                unexpected_message=(
                    "The combined exact-source automatic report failed safely."
                ),
            )
        warnings = [
            ApiWarning(
                category=warning,
                message=(
                    "The fresh cross-source relation could not be revalidated; "
                    "source-local report coverage remains explicit."
                ),
            )
            for warning in result.warnings
        ]
        return captured_report_response(
            data,
            regeneration_descriptor=regeneration_descriptor,
            response_too_large_message=(
                "The combined exact-source automatic-report response exceeded "
                "its bounded size."
            ),
            warnings=warnings,
        )

    @backend.post(IGDB_STEAM_STORE_REPORT_PATH, response_model=ApiEnvelope)
    async def run_selected_igdb_steam_store_report(
        report_request: SelectedIgdbSteamResearchReportRequest,
        http_request: Request,
    ) -> JSONResponse | ApiEnvelope:
        if http_request.query_params:
            return _json_response(
                _error(
                    "research_report_input",
                    "Unexpected query parameters are not allowed for the limited "
                    "multi-source report.",
                ),
                status_code=400,
            )
        regeneration_descriptor = build_igdb_steam_store_descriptor(report_request)
        try:
            result = await resolved_selected_igdb_steam_report_service.run(
                report_request
            )
            data = selected_igdb_steam_research_report_run_data(
                report_request,
                result,
            )
        except SelectedIgdbSteamResearchReportError as exc:
            return _json_response(
                _error(exc.category, exc.message),
                status_code=exc.status_code,
            )
        except SteamStoreProductPageError as exc:
            return _json_response(
                _error(cast(ErrorCategory, exc.category), exc.message, field=exc.field),
                status_code=exc.status_code,
            )
        except IgdbGameProfileSourceError as exc:
            return _json_response(
                _error(cast(ErrorCategory, exc.category), exc.message),
                status_code=exc.status_code,
            )
        except ResearchReportPipelineError as exc:
            return _research_report_error_response(
                exc,
                unexpected_message=(
                    "The limited multi-source automatic report failed safely."
                ),
            )
        return captured_report_response(
            data,
            regeneration_descriptor=regeneration_descriptor,
            response_too_large_message=(
                "The limited multi-source automatic-report response exceeded "
                "its bounded size."
            ),
        )

    @backend.post(IGDB_STEAM_STORE_USER_PAGE_PATH, response_model=ApiEnvelope)
    async def run_selected_igdb_steam_store_user_page(
        http_request: Request,
    ) -> JSONResponse | ApiEnvelope:
        try:
            handoff_request = await parse_steam_browser_handoff_request(http_request)
        except SteamBrowserHandoffApiError as exc:
            return _json_response(
                _error(cast(ErrorCategory, exc.category), exc.message),
                status_code=exc.status_code,
            )
        try:
            if isinstance(handoff_request, SteamBrowserHandoffBeginRequest):
                issue = resolved_steam_browser_handoff_coordinator.begin(
                    SteamBrowserResearchComposite.from_request(handoff_request)
                )
                return _success(steam_browser_pairing_data(issue))
            if isinstance(handoff_request, SteamBrowserHandoffCancelRequest):
                resolved_steam_browser_handoff_coordinator.cancel(handoff_request)
                if handoff_request.cancel_reason == "source_age_assurance_unsupported":
                    return _json_response(
                        _error(
                            "source_age_assurance_unsupported",
                            "Account- or payment-linked age assurance is unsupported; "
                            "this result records only the user's explicit declaration.",
                        ),
                        status_code=409,
                    )
                return _success(steam_browser_cancel_data(handoff_request))
            if not isinstance(handoff_request, SteamBrowserHandoffSubmitRequest):
                raise RuntimeError("Unexpected Steam browser handoff stage")
            submission = SteamBrowserSubmission.from_request(handoff_request)
            regeneration_descriptor = build_igdb_steam_store_browser_descriptor(
                submission.composite
            )
            browser_run = resolved_selected_igdb_steam_browser_report_service.run(
                submission,
                handoff_request.page_html,
            )
            del handoff_request
            result = await browser_run
            data = steam_browser_report_run_data(submission, result)
        except SteamBrowserHandoffError as exc:
            return _json_response(
                _error(cast(ErrorCategory, exc.category), exc.message, field=exc.field),
                status_code=exc.status_code,
            )
        except SelectedIgdbSteamBrowserResearchReportError as exc:
            return _json_response(
                _error(cast(ErrorCategory, exc.category), exc.message),
                status_code=exc.status_code,
            )
        except SteamBrowserPageError as exc:
            return _json_response(
                _error(cast(ErrorCategory, exc.category), exc.message, field=exc.field),
                status_code=exc.status_code,
            )
        except SteamStoreHtmlProjectionError as exc:
            return _json_response(
                _error(cast(ErrorCategory, exc.category), exc.message, field=exc.field),
                status_code=(
                    409 if exc.category == "source_identity_mismatch" else 502
                ),
            )
        except IgdbGameProfileSourceError as exc:
            return _json_response(
                _error(cast(ErrorCategory, exc.category), exc.message),
                status_code=exc.status_code,
            )
        except ResearchReportPipelineError as exc:
            return _research_report_error_response(
                exc,
                unexpected_message=(
                    "The browser-assisted limited report failed safely."
                ),
            )
        return captured_report_response(
            data,
            regeneration_descriptor=regeneration_descriptor,
            response_too_large_message=(
                "The browser-assisted automatic-report response exceeded its "
                "bounded size."
            ),
        )

    @backend.post(
        IGDB_STEAM_PLAYER_FEEDBACK_REPORT_PATH,
        response_model=ApiEnvelope,
    )
    async def run_selected_igdb_steam_player_feedback_report(
        report_request: SelectedIgdbSteamResearchReportRequest,
        http_request: Request,
    ) -> JSONResponse | ApiEnvelope:
        if http_request.query_params:
            return _json_response(
                _error(
                    "research_report_input",
                    "Unexpected query parameters are not allowed for the bilingual "
                    "player-feedback report.",
                ),
                status_code=400,
            )

        async def disconnected() -> bool:
            return await http_request.is_disconnected()

        regeneration_descriptor = build_igdb_steam_player_feedback_descriptor(
            report_request
        )
        try:
            result = await resolve_player_feedback_report_service().run(
                report_request,
                cancel_probe=disconnected,
            )
            data = selected_igdb_steam_player_feedback_run_data(
                report_request,
                result,
            )
            warning_prefix = player_feedback_current_response_warnings(result)
        except SelectedIgdbSteamPlayerFeedbackResearchReportError as exc:
            return _json_response(
                _error(cast(ErrorCategory, exc.category), exc.message, field=exc.field),
                status_code=exc.status_code,
            )
        except SteamStoreProductPageError as exc:
            return _json_response(
                _error(cast(ErrorCategory, exc.category), exc.message, field=exc.field),
                status_code=exc.status_code,
            )
        except IgdbGameProfileSourceError as exc:
            return _json_response(
                _error(cast(ErrorCategory, exc.category), exc.message),
                status_code=exc.status_code,
            )
        except ResearchReportPipelineError as exc:
            return _research_report_error_response(
                exc,
                unexpected_message=(
                    "The bilingual player-feedback report failed safely."
                ),
            )
        return captured_report_response(
            data,
            regeneration_descriptor=regeneration_descriptor,
            response_too_large_message=(
                "The bilingual player-feedback response exceeded its bounded size."
            ),
            warnings=tuple(
                ApiWarning(category=category, message=message)
                for category, message in warning_prefix
            ),
        )

    @backend.post(
        IGDB_STEAM_PLAYER_FEEDBACK_USER_PAGE_PATH,
        response_model=ApiEnvelope,
    )
    async def run_selected_igdb_steam_player_feedback_user_page(
        http_request: Request,
    ) -> JSONResponse | ApiEnvelope:
        try:
            handoff_request = await parse_steam_browser_handoff_request(http_request)
        except SteamBrowserHandoffApiError as exc:
            return _json_response(
                _error(cast(ErrorCategory, exc.category), exc.message),
                status_code=exc.status_code,
            )
        try:
            if isinstance(handoff_request, SteamBrowserHandoffBeginRequest):
                issue = resolved_steam_player_feedback_handoff_coordinator.begin(
                    SteamBrowserResearchComposite.from_request(handoff_request)
                )
                return _success(player_feedback_browser_pairing_data(issue))
            if isinstance(handoff_request, SteamBrowserHandoffCancelRequest):
                resolved_steam_player_feedback_handoff_coordinator.cancel(
                    handoff_request
                )
                if handoff_request.cancel_reason == "source_age_assurance_unsupported":
                    return _json_response(
                        _error(
                            "source_age_assurance_unsupported",
                            "Account- or payment-linked age assurance is unsupported; "
                            "this result records only the user's explicit declaration.",
                        ),
                        status_code=409,
                    )
                return _success(player_feedback_browser_cancel_data(handoff_request))
            if not isinstance(handoff_request, SteamBrowserHandoffSubmitRequest):
                raise RuntimeError("Unexpected Steam browser handoff stage")
            submission = SteamBrowserSubmission.from_request(handoff_request)
            regeneration_descriptor = (
                build_igdb_steam_player_feedback_browser_descriptor(
                    submission.composite
                )
            )

            async def disconnected() -> bool:
                return await http_request.is_disconnected()

            browser_run = resolve_player_feedback_browser_report_service().run(
                submission,
                handoff_request.page_html,
                cancel_probe=disconnected,
            )
            del handoff_request
            result = await browser_run
            data = player_feedback_browser_report_run_data(submission, result)
            warning_prefix = player_feedback_current_response_warnings(result)
        except SteamBrowserHandoffError as exc:
            return _json_response(
                _error(cast(ErrorCategory, exc.category), exc.message, field=exc.field),
                status_code=exc.status_code,
            )
        except SelectedIgdbSteamPlayerFeedbackResearchReportError as exc:
            return _json_response(
                _error(cast(ErrorCategory, exc.category), exc.message, field=exc.field),
                status_code=exc.status_code,
            )
        except SteamBrowserPageError as exc:
            return _json_response(
                _error(cast(ErrorCategory, exc.category), exc.message, field=exc.field),
                status_code=exc.status_code,
            )
        except SteamStoreHtmlProjectionError as exc:
            return _json_response(
                _error(cast(ErrorCategory, exc.category), exc.message, field=exc.field),
                status_code=(
                    409 if exc.category == "source_identity_mismatch" else 502
                ),
            )
        except IgdbGameProfileSourceError as exc:
            return _json_response(
                _error(cast(ErrorCategory, exc.category), exc.message),
                status_code=exc.status_code,
            )
        except ResearchReportPipelineError as exc:
            return _research_report_error_response(
                exc,
                unexpected_message=(
                    "The browser-assisted bilingual player-feedback report failed "
                    "safely."
                ),
            )
        return captured_report_response(
            data,
            regeneration_descriptor=regeneration_descriptor,
            response_too_large_message=(
                "The browser-assisted bilingual player-feedback response "
                "exceeded its bounded size."
            ),
            warnings=tuple(
                ApiWarning(category=category, message=message)
                for category, message in warning_prefix
            ),
        )

    @backend.post(_IDENTITY_LOCAL_PATH, response_model=ApiEnvelope)
    async def resolve_game_identity(
        identity_request: IdentityResolveRequest,
        http_request: Request,
    ) -> JSONResponse:
        if http_request.query_params:
            return _json_response(
                _error(
                    "identity_input",
                    (
                        "Unexpected query parameters are not allowed for game "
                        "identity lookup."
                    ),
                ),
                status_code=400,
            )
        try:
            result = await resolved_identity_service.resolve(identity_request)
        except IdentityServiceError as exc:
            return _identity_error_response(exc)
        return _identity_result_response(result)

    @backend.post(_WIKIDATA_IDENTITY_LOCAL_PATH, response_model=ApiEnvelope)
    async def resolve_wikidata_game_identity(
        identity_request: WikidataIdentityResolveRequest,
        http_request: Request,
    ) -> JSONResponse:
        if http_request.query_params:
            return _json_response(
                _error(
                    "identity_input",
                    (
                        "Unexpected query parameters are not allowed for Wikidata "
                        "game identity lookup."
                    ),
                ),
                status_code=400,
            )
        try:
            result = await resolved_wikidata_identity_service.resolve(identity_request)
        except WikidataIdentityServiceError as exc:
            return _wikidata_identity_error_response(exc)
        return _wikidata_identity_result_response(result)

    @backend.post(GAME_IDENTITY_MATCH_RESOLVE_PATH, response_model=ApiEnvelope)
    async def resolve_provider_neutral_game_matches(
        match_request: GameIdentityMatchResolveRequest,
        http_request: Request,
    ) -> JSONResponse:
        if http_request.query_params:
            return _json_response(
                _error(
                    "identity_input",
                    (
                        "Unexpected query parameters are not allowed for "
                        "provider-neutral game match resolution."
                    ),
                ),
                status_code=400,
            )
        try:
            result = await resolved_game_identity_match_service.resolve(match_request)
        except GameIdentityMatchServiceError as exc:
            return _game_identity_match_error_response(exc)
        return _game_identity_match_result_response(result)

    @backend.post(_STEAM_NEWS_LOCAL_PATH, response_model=ApiEnvelope)
    async def fetch_steam_news_source_candidates(
        source_request: SteamNewsFetchRequest,
        http_request: Request,
    ) -> JSONResponse:
        if http_request.query_params:
            return _json_response(
                _error(
                    "source_input",
                    (
                        "Unexpected query parameters are not allowed for "
                        "Steam News intake."
                    ),
                ),
                status_code=400,
            )
        client = (
            steam_news_client
            if steam_news_client is not None
            else HttpxSteamNewsClient()
        )
        if steam_news_clock is None:
            result = await fetch_steam_news_candidates(client, source_request.app_ids)
        else:
            result = await fetch_steam_news_candidates(
                client,
                source_request.app_ids,
                clock=steam_news_clock,
            )
        envelope = ApiEnvelope(
            data=result.data,
            warnings=[
                ApiWarning(category=issue.category, message=issue.message)
                for issue in result.warnings
            ],
            errors=[
                ApiError(
                    category=cast(ErrorCategory, issue.category),
                    message=issue.message,
                    field=issue.field,
                )
                for issue in result.errors
            ],
        )
        return _json_response(envelope, status_code=result.status_code)

    @backend.post(
        REPORT_REGENERATION_INTENT_CREATE_PATH,
        response_model=ApiEnvelope,
    )
    async def create_report_regeneration_intent(
        report_id: str,
        http_request: Request,
    ) -> JSONResponse:
        input_error = await history_request_input_error(
            http_request, report_id=report_id
        )
        if input_error is not None:
            return input_error
        try:
            context = required_report_history_service().read_regeneration_context(
                report_id
            )
            issue = resolved_report_regeneration_intent_coordinator.create(
                regeneration_binding(context)
            )
            data = regeneration_intent_data(issue)
        except _ApiRequestError as exc:
            return _api_request_error_response(exc)
        except AutomaticReportHistoryError:
            return regeneration_error_response(
                ReportRegenerationIntentError(
                    "research_report_regeneration_unavailable",
                    "Same-scope regeneration is unavailable for this report.",
                )
            )
        except ReportRegenerationIntentError as exc:
            return regeneration_error_response(exc)
        return history_success_response(
            data,
            response_byte_limit=MAX_REGENERATION_INTENT_RESPONSE_BYTES,
        )

    @backend.post(REPORT_REGENERATION_DIRECT_RUN_PATH, response_model=ApiEnvelope)
    async def run_report_regeneration_intent(
        http_request: Request,
    ) -> JSONResponse:
        try:
            intent_request = await parse_regeneration_intent_run_request(http_request)
        except ReportRegenerationApiError as exc:
            return _json_response(
                _error(cast(ErrorCategory, exc.category), exc.message),
                status_code=exc.status_code,
            )
        try:
            binding = resolved_report_regeneration_intent_coordinator.consume(
                intent_request.regeneration_intent_id,
                execution_kind="direct",
                browser_capability=None,
            )
            binding = revalidate_regeneration_binding(binding)
            report_request = request_from_regeneration_descriptor(
                binding.regeneration_descriptor
            )
            warnings: list[ApiWarning] = []
            if isinstance(report_request, SelectedIgdbResearchReportRequest):
                igdb_result = await resolved_selected_igdb_report_service.run(
                    report_request
                )
                data = selected_igdb_research_report_run_data(
                    report_request, igdb_result
                )
                response_too_large_message = (
                    "The regenerated selected-game automatic-report response exceeded "
                    "its bounded size."
                )
            elif isinstance(report_request, SelectedWikidataResearchReportRequest):
                wikidata_result = await resolved_selected_wikidata_report_service.run(
                    report_request
                )
                data = selected_wikidata_research_report_run_data(
                    report_request, wikidata_result
                )
                response_too_large_message = (
                    "The regenerated exact-QID automatic-report response exceeded its "
                    "bounded size."
                )
            elif isinstance(report_request, SelectedIgdbWikidataResearchReportRequest):
                combined_result = (
                    await resolve_selected_igdb_wikidata_report_service().run(
                        report_request
                    )
                )
                data = selected_igdb_wikidata_research_report_run_data(
                    report_request, combined_result
                )
                warnings = [
                    ApiWarning(
                        category=warning,
                        message=(
                            "The fresh cross-source relation could not be revalidated; "
                            "source-local report coverage remains explicit."
                        ),
                    )
                    for warning in combined_result.warnings
                ]
                response_too_large_message = (
                    "The regenerated combined exact-source automatic-report response "
                    "exceeded its bounded size."
                )
            elif isinstance(report_request, SelectedIgdbSteamResearchReportRequest):
                if binding.generation_operation == (
                    "research_report_igdb_steam_store_profile_run"
                ):
                    steam_result = await (
                        resolve_steam_regeneration_report_service().run(report_request)
                    )
                    data = selected_igdb_steam_research_report_run_data(
                        report_request, steam_result
                    )
                    response_too_large_message = (
                        "The regenerated limited multi-source automatic-report "
                        "response exceeded its bounded size."
                    )
                elif binding.generation_operation == (
                    "research_report_igdb_steam_store_player_feedback_run"
                ):

                    async def disconnected() -> bool:
                        return await http_request.is_disconnected()

                    feedback_service = resolve_feedback_regeneration_report_service()
                    feedback_result = await feedback_service.run(
                        report_request,
                        cancel_probe=disconnected,
                    )
                    data = selected_igdb_steam_player_feedback_run_data(
                        report_request, feedback_result
                    )
                    warnings = [
                        ApiWarning(category=category, message=message)
                        for category, message in (
                            player_feedback_current_response_warnings(feedback_result)
                        )
                    ]
                    response_too_large_message = (
                        "The regenerated bilingual player-feedback response exceeded "
                        "its bounded size."
                    )
                else:
                    raise ReportRegenerationIntentError(
                        "research_report_regeneration_intent_stale",
                        "The same-scope regeneration intent is unavailable or stale.",
                    )
            else:
                raise ReportRegenerationIntentError(
                    "research_report_regeneration_intent_stale",
                    "The same-scope regeneration intent is unavailable or stale.",
                )
        except ReportRegenerationDescriptorError:
            return regeneration_error_response(
                ReportRegenerationIntentError(
                    "research_report_regeneration_intent_stale",
                    "The same-scope regeneration intent is unavailable or stale.",
                )
            )
        except ReportRegenerationIntentError as exc:
            return regeneration_error_response(exc)
        except (
            SelectedIgdbResearchReportError,
            SelectedWikidataResearchReportError,
            SelectedIgdbWikidataResearchReportError,
            SelectedIgdbSteamResearchReportError,
            SelectedIgdbSteamPlayerFeedbackResearchReportError,
        ) as exc:
            return _json_response(
                _error(
                    cast(ErrorCategory, exc.category),
                    exc.message,
                    field=getattr(exc, "field", None),
                ),
                status_code=exc.status_code,
            )
        except (
            IgdbGameProfileSourceError,
            WikidataGameProfileSourceError,
            SteamStoreProductPageError,
        ) as exc:
            return _json_response(
                _error(
                    cast(ErrorCategory, exc.category),
                    exc.message,
                    field=getattr(exc, "field", None),
                ),
                status_code=exc.status_code,
            )
        except ResearchReportPipelineError as exc:
            return _research_report_error_response(
                exc,
                unexpected_message="The same-scope regeneration failed safely.",
            )
        return captured_report_response(
            data,
            regeneration_descriptor=binding.regeneration_descriptor,
            response_too_large_message=response_too_large_message,
            warnings=warnings,
            lineage=regeneration_lineage(binding),
        )

    async def run_browser_assisted_report_regeneration(
        http_request: Request,
        *,
        capability: Literal["steam_store_profile", "player_feedback"],
    ) -> JSONResponse:
        try:
            handoff_request = await parse_regeneration_browser_request(http_request)
        except ReportRegenerationApiError as exc:
            return _json_response(
                _error(cast(ErrorCategory, exc.category), exc.message),
                status_code=exc.status_code,
            )
        handoff_coordinator = (
            resolved_regeneration_steam_handoff_coordinator
            if capability == "steam_store_profile"
            else resolved_regeneration_player_feedback_handoff_coordinator
        )
        try:
            if isinstance(handoff_request, RegenerationBrowserBeginRequest):
                binding = resolved_report_regeneration_intent_coordinator.consume(
                    handoff_request.regeneration_intent_id,
                    execution_kind="browser_assisted",
                    browser_capability=capability,
                )
                binding = revalidate_regeneration_binding(binding)
                composite = request_from_regeneration_descriptor(
                    binding.regeneration_descriptor
                )
                if not isinstance(composite, SteamBrowserResearchComposite):
                    raise ReportRegenerationIntentError(
                        "research_report_regeneration_intent_stale",
                        "The same-scope regeneration intent is unavailable or stale.",
                    )
                handoff_coordinator.register_eligibility(composite)
                issue = handoff_coordinator.begin(composite)
                resolved_report_regeneration_browser_context_coordinator.bind(
                    issue.pairing_id,
                    binding,
                    composite,
                    capability,
                )
                return _json_response(
                    _success(regeneration_browser_pairing_data(issue, capability)),
                    status_code=200,
                )
            if isinstance(handoff_request, SteamBrowserHandoffCancelRequest):
                handoff_coordinator.cancel(handoff_request)
                resolved_report_regeneration_browser_context_coordinator.cancel(
                    handoff_request.pairing_id
                )
                if handoff_request.cancel_reason == (
                    "source_age_assurance_unsupported"
                ):
                    return _json_response(
                        _error(
                            "source_age_assurance_unsupported",
                            "Account- or payment-linked age assurance is unsupported; "
                            "this result records only the user's explicit declaration.",
                        ),
                        status_code=409,
                    )
                return _json_response(
                    _success(
                        regeneration_browser_cancel_data(handoff_request, capability)
                    ),
                    status_code=200,
                )
            if not isinstance(handoff_request, SteamBrowserHandoffSubmitRequest):
                raise RuntimeError("Unexpected regeneration browser handoff stage")
            submission = SteamBrowserSubmission.from_request(handoff_request)
            handoff_coordinator.validate_submission(submission)
            context = resolved_report_regeneration_browser_context_coordinator.validate(
                submission.pairing_id,
                browser_capability=capability,
                composite=submission.composite,
            )
            try:
                binding = revalidate_regeneration_binding(context.binding)
                composite = request_from_regeneration_descriptor(
                    binding.regeneration_descriptor
                )
                if composite != submission.composite:
                    raise ReportRegenerationIntentError(
                        "research_report_regeneration_intent_stale",
                        "The same-scope regeneration intent is unavailable or stale.",
                    )
            except (
                ReportRegenerationDescriptorError,
                ReportRegenerationIntentError,
            ) as exc:
                handoff_coordinator.consume_submission(submission)
                resolved_report_regeneration_browser_context_coordinator.cancel(
                    submission.pairing_id
                )
                if isinstance(exc, ReportRegenerationIntentError):
                    raise
                raise ReportRegenerationIntentError(
                    "research_report_regeneration_intent_stale",
                    "The same-scope regeneration intent is unavailable or stale.",
                ) from None
            resolved_report_regeneration_browser_context_coordinator.consume(
                submission.pairing_id
            )
            if capability == "steam_store_profile":
                profile_browser_service = (
                    resolve_steam_regeneration_browser_report_service()
                )
                profile_browser_run = profile_browser_service.run(
                    submission,
                    handoff_request.page_html,
                )
                del handoff_request
                profile_browser_result = await profile_browser_run
                data = steam_browser_report_run_data(submission, profile_browser_result)
                warnings: list[ApiWarning] = []
                response_too_large_message = (
                    "The regenerated browser-assisted automatic-report response "
                    "exceeded its bounded size."
                )
            else:

                async def disconnected() -> bool:
                    return await http_request.is_disconnected()

                feedback_browser_service = (
                    resolve_feedback_regeneration_browser_report_service()
                )
                feedback_browser_run = feedback_browser_service.run(
                    submission,
                    handoff_request.page_html,
                    cancel_probe=disconnected,
                )
                del handoff_request
                feedback_browser_result = await feedback_browser_run
                data = player_feedback_browser_report_run_data(
                    submission, feedback_browser_result
                )
                warnings = [
                    ApiWarning(category=category, message=message)
                    for category, message in player_feedback_current_response_warnings(
                        feedback_browser_result
                    )
                ]
                response_too_large_message = (
                    "The regenerated browser-assisted bilingual player-feedback "
                    "response exceeded its bounded size."
                )
        except ReportRegenerationIntentError as exc:
            return regeneration_error_response(exc)
        except SteamBrowserHandoffError as exc:
            return _json_response(
                _error(cast(ErrorCategory, exc.category), exc.message, field=exc.field),
                status_code=exc.status_code,
            )
        except (
            SelectedIgdbSteamBrowserResearchReportError,
            SelectedIgdbSteamPlayerFeedbackResearchReportError,
        ) as exc:
            return _json_response(
                _error(
                    cast(ErrorCategory, exc.category),
                    exc.message,
                    field=getattr(exc, "field", None),
                ),
                status_code=exc.status_code,
            )
        except SteamBrowserPageError as exc:
            return _json_response(
                _error(cast(ErrorCategory, exc.category), exc.message, field=exc.field),
                status_code=exc.status_code,
            )
        except SteamStoreHtmlProjectionError as exc:
            return _json_response(
                _error(cast(ErrorCategory, exc.category), exc.message, field=exc.field),
                status_code=(
                    409 if exc.category == "source_identity_mismatch" else 502
                ),
            )
        except IgdbGameProfileSourceError as exc:
            return _json_response(
                _error(cast(ErrorCategory, exc.category), exc.message),
                status_code=exc.status_code,
            )
        except ResearchReportPipelineError as exc:
            return _research_report_error_response(
                exc,
                unexpected_message=(
                    "The browser-assisted same-scope regeneration failed safely."
                ),
            )
        return captured_report_response(
            data,
            regeneration_descriptor=binding.regeneration_descriptor,
            response_too_large_message=response_too_large_message,
            warnings=warnings,
            lineage=regeneration_lineage(binding),
        )

    @backend.post(
        REPORT_REGENERATION_STEAM_STORE_USER_PAGE_PATH,
        response_model=ApiEnvelope,
    )
    async def run_steam_store_browser_assisted_report_regeneration(
        http_request: Request,
    ) -> JSONResponse:
        return await run_browser_assisted_report_regeneration(
            http_request, capability="steam_store_profile"
        )

    @backend.post(
        REPORT_REGENERATION_PLAYER_FEEDBACK_USER_PAGE_PATH,
        response_model=ApiEnvelope,
    )
    async def run_player_feedback_browser_assisted_report_regeneration(
        http_request: Request,
    ) -> JSONResponse:
        return await run_browser_assisted_report_regeneration(
            http_request, capability="player_feedback"
        )

    @backend.get(REPORT_HISTORY_PATH, response_model=ApiEnvelope)
    async def list_report_history(http_request: Request) -> JSONResponse:
        input_error = await history_request_input_error(http_request)
        if input_error is not None:
            return input_error
        try:
            result = required_report_history_service().list()
            data = history_list_data(result).model_dump(mode="json")
        except _ApiRequestError as exc:
            return _api_request_error_response(exc)
        except AutomaticReportHistoryError as exc:
            return history_error_response(exc, action="list")
        except AutomaticReportHistoryApiProjectionError:
            return _json_response(
                _error(
                    "report_history_record",
                    "Automatic-report history could not be read safely.",
                ),
                status_code=409,
            )
        return history_success_response(
            data,
            response_byte_limit=MAX_REPORT_HISTORY_LIST_RESPONSE_BYTES,
        )

    @backend.get(f"{REPORT_HISTORY_PATH}/{{report_id}}", response_model=ApiEnvelope)
    async def read_report_history(
        report_id: str,
        http_request: Request,
    ) -> JSONResponse:
        input_error = await history_request_input_error(
            http_request, report_id=report_id
        )
        if input_error is not None:
            return input_error
        try:
            result = required_report_history_service().read(report_id)
            data = history_read_data(result).model_dump(mode="json")
        except _ApiRequestError as exc:
            return _api_request_error_response(exc)
        except AutomaticReportHistoryError as exc:
            return history_error_response(exc, action="read")
        except AutomaticReportHistoryApiProjectionError:
            return _json_response(
                _error(
                    "report_history_record",
                    "Automatic-report history could not be read safely.",
                ),
                status_code=409,
            )
        return history_success_response(
            data,
            response_byte_limit=MAX_REPORT_HISTORY_DETAIL_RESPONSE_BYTES,
        )

    @backend.delete(f"{REPORT_HISTORY_PATH}/{{report_id}}", response_model=ApiEnvelope)
    async def delete_report_history(
        report_id: str,
        http_request: Request,
    ) -> JSONResponse:
        input_error = await history_request_input_error(
            http_request, report_id=report_id
        )
        if input_error is not None:
            return input_error
        try:
            result = required_report_history_service().delete(report_id)
            data = history_delete_data(result).model_dump(mode="json")
        except _ApiRequestError as exc:
            return _api_request_error_response(exc)
        except AutomaticReportHistoryError as exc:
            return history_error_response(exc, action="delete")
        return history_success_response(
            data,
            response_byte_limit=MAX_REPORT_HISTORY_DELETE_RESPONSE_BYTES,
        )

    @backend.post("/api/projects", response_model=ApiEnvelope)
    def create_project(
        request: ProjectCreateRequest,
    ) -> JSONResponse | ApiEnvelope:
        try:
            service = _configured_project_service(runtime_settings)
            result = create_project_result(service, request)
            try:
                return _json_response(
                    _success(create_project_data(result)),
                    status_code=200,
                )
            except (TypeError, ValueError, ValidationError) as exc:
                if result.created:
                    service.rollback_completed_project(result)
                raise StorageValidationError(
                    "The completed project success response could not be built safely."
                ) from exc
        except _ApiRequestError as exc:
            return _api_request_error_response(exc)
        except ProjectCaptureConflictError:
            conflict_message = (
                "The capture ID conflicts with different project metadata."
                if request.decision_continuity_capture is None
                else (
                    "The capture ID conflicts with a different completed-project "
                    "capture."
                )
            )
            return _json_response(
                _error(
                    "project_record",
                    conflict_message,
                    field="capture_id",
                ),
                status_code=409,
            )
        except (
            StorageNotFoundError,
            StorageValidationError,
            StorageVersionError,
            StorageWriteError,
        ) as exc:
            if (
                isinstance(exc, StorageWriteError)
                and request.decision_continuity_capture is None
            ):
                return _json_response(
                    _error(
                        "project_record",
                        "The project metadata could not be saved safely.",
                    ),
                    status_code=500,
                )
            return _project_record_error_response(exc, action="create")

    @backend.get("/api/projects", response_model=ApiEnvelope)
    def list_projects() -> JSONResponse | ApiEnvelope:
        try:
            service = _configured_project_service(runtime_settings)
            return _success(list_projects_data(service))
        except _ApiRequestError as exc:
            return _api_request_error_response(exc)
        except (
            StorageNotFoundError,
            StorageValidationError,
            StorageVersionError,
            StorageWriteError,
        ) as exc:
            return _project_record_error_response(exc)

    @backend.get("/api/projects/{project_id}", response_model=ApiEnvelope)
    def show_project(project_id: str) -> JSONResponse | ApiEnvelope:
        try:
            service = _configured_project_service(runtime_settings)
            return _success(show_project_data(service, project_id))
        except _ApiRequestError as exc:
            return _api_request_error_response(exc)
        except (
            StorageNotFoundError,
            StorageValidationError,
            StorageVersionError,
            StorageWriteError,
        ) as exc:
            return _project_record_error_response(exc, field="project_id")

    @backend.get(
        "/api/projects/{project_id}/runs/{run_id}/decision-context",
        response_model=ApiEnvelope,
    )
    def show_decision_context(project_id: str, run_id: str) -> JSONResponse:
        try:
            service = _configured_project_service(runtime_settings)
            response = _json_response(
                _success(decision_context_data(service, project_id, run_id)),
                status_code=200,
            )
            response.headers["Cache-Control"] = "no-store"
            return response
        except _ApiRequestError as exc:
            response = _api_request_error_response(exc)
            response.headers["Cache-Control"] = "no-store"
            return response
        except (
            StorageNotFoundError,
            StorageValidationError,
            StorageVersionError,
            StorageWriteError,
        ) as exc:
            response = _project_record_error_response(exc)
            response.headers["Cache-Control"] = "no-store"
            return response

    @backend.delete("/api/projects/{project_id}", response_model=ApiEnvelope)
    def delete_project(project_id: str) -> JSONResponse | ApiEnvelope:
        try:
            service = _configured_project_service(runtime_settings)
            return _success(delete_project_data(service, project_id))
        except _ApiRequestError as exc:
            return _api_request_error_response(exc)
        except (
            StorageNotFoundError,
            StorageValidationError,
            StorageVersionError,
            StorageWriteError,
        ) as exc:
            return _project_record_error_response(exc, field="project_id")

    @backend.post("/api/examples/{example_id}/run", response_model=ApiEnvelope)
    def run_example(example_id: str) -> JSONResponse | ApiEnvelope:
        try:
            example_pack = get_example_pack_by_cli_id(example_id)
        except ValueError:
            available_ids = ", ".join(
                example_pack.cli_id for example_pack in EXAMPLE_PACKS
            )
            return _json_response(
                _error(
                    "unknown_example_id",
                    f"Unknown example ID. Available example IDs: {available_ids}.",
                    field="example_id",
                ),
                status_code=404,
            )

        try:
            result = run_example_pack_analysis(
                example_pack,
                settings=runtime_settings,
            )
        except AnalysisPipelineError:
            return _json_response(
                _error(
                    "analysis_failed",
                    "The selected example could not be analyzed.",
                    field="example_id",
                ),
                status_code=500,
            )
        except ValueError:
            return _json_response(
                _error(
                    "analysis_failed",
                    "The selected example pack is not available.",
                    field="example_id",
                ),
                status_code=500,
            )

        try:
            return _success(_run_data(example_pack, result))
        except AnalysisPipelineError:
            return _json_response(
                _error(
                    "invalid_export",
                    "The selected example completed but returned an invalid export.",
                ),
                status_code=500,
            )

    @backend.post("/api/custom/preview", response_model=ApiEnvelope)
    async def preview_custom(
        title: Annotated[str | None, Form()] = None,
        target_market: Annotated[str | None, Form()] = None,
        platforms: Annotated[str | None, Form()] = None,
        genre: Annotated[str | None, Form()] = None,
        audience: Annotated[str | None, Form()] = None,
        business_question: Annotated[str | None, Form()] = None,
        competitors: Annotated[UploadFile | None, File()] = None,
        feedback: Annotated[UploadFile | None, File()] = None,
    ) -> JSONResponse | ApiEnvelope:
        try:
            request_title, request_files = await _read_custom_request(
                title, competitors, feedback
            )
            preview = preview_custom_inputs(
                project_title=request_title,
                competitor_csv=request_files.competitor.contents,
                competitor_filename=request_files.competitor.filename,
                feedback_txt=request_files.feedback.contents,
                feedback_filename=request_files.feedback.filename,
                target_market=target_market,
                platforms=platforms,
                genre=genre,
                audience=audience,
                business_question=business_question,
            )
        except _ApiRequestError as exc:
            return _api_request_error_response(exc)
        except CustomInputError as exc:
            return _api_request_error_response(_api_error_from_custom_input_error(exc))
        except ValueError as exc:
            return _api_request_error_response(_api_error_from_value_error(exc))
        except ValidationError as exc:
            return _api_request_error_response(_api_error_from_validation_error(exc))

        return _success(_preview_data(preview))

    @backend.post("/api/custom/run", response_model=ApiEnvelope)
    async def run_custom(
        title: Annotated[str | None, Form()] = None,
        target_market: Annotated[str | None, Form()] = None,
        platforms: Annotated[str | None, Form()] = None,
        genre: Annotated[str | None, Form()] = None,
        audience: Annotated[str | None, Form()] = None,
        business_question: Annotated[str | None, Form()] = None,
        competitors: Annotated[UploadFile | None, File()] = None,
        feedback: Annotated[UploadFile | None, File()] = None,
    ) -> JSONResponse | ApiEnvelope:
        try:
            request_title, request_files = await _read_custom_request(
                title, competitors, feedback
            )
            result = run_custom_analysis(
                project_title=request_title,
                competitor_csv=request_files.competitor.contents,
                competitor_filename=request_files.competitor.filename,
                feedback_txt=request_files.feedback.contents,
                feedback_filename=request_files.feedback.filename,
                target_market=target_market,
                platforms=platforms,
                genre=genre,
                audience=audience,
                business_question=business_question,
                settings=runtime_settings,
            )
        except _ApiRequestError as exc:
            return _api_request_error_response(exc)
        except CustomInputError as exc:
            return _api_request_error_response(_api_error_from_custom_input_error(exc))
        except ValueError as exc:
            return _api_request_error_response(_api_error_from_value_error(exc))
        except ValidationError as exc:
            return _api_request_error_response(_api_error_from_validation_error(exc))
        except AnalysisPipelineError as exc:
            return _api_request_error_response(_api_error_from_pipeline_error(exc))

        try:
            return _success(_custom_run_data(result))
        except AnalysisPipelineError:
            return _json_response(
                _error(
                    "invalid_export",
                    "The custom analysis completed but returned an invalid export.",
                ),
                status_code=500,
            )

    return backend


app = create_app()
