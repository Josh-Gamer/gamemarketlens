"""Local-only FastAPI wrapper over the existing shared service paths."""

from __future__ import annotations

import json
from collections.abc import Sequence
from contextlib import suppress
from dataclasses import dataclass
from typing import Annotated, Any, Literal

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, ValidationError

from game_market_intel.config import AppSettings, load_settings
from game_market_intel.examples import (
    EXAMPLE_PACKS,
    ExamplePack,
    get_example_pack_by_cli_id,
    run_example_pack_analysis,
)
from game_market_intel.ingestion import (
    MAX_UPLOAD_BYTES,
    CustomInputPreview,
    preview_custom_inputs,
)
from game_market_intel.models import AnalysisResult
from game_market_intel.services.analysis import (
    AnalysisPipelineError,
    run_custom_analysis,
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


def _example_summary(example_pack: ExamplePack) -> dict[str, str]:
    return {
        "id": example_pack.cli_id,
        "label": example_pack.label,
        "description": example_pack.description,
        "service_path": example_pack.service_path,
    }


def _json_export_payload(result: AnalysisResult) -> dict[str, Any]:
    payload: Any = json.loads(result.json_export)
    if not isinstance(payload, dict):
        raise AnalysisPipelineError("JSON export is invalid; expected an object.")
    return payload


def _dict_field(payload: dict[str, Any], field_name: str) -> dict[str, Any]:
    value = payload.get(field_name)
    if not isinstance(value, dict):
        raise AnalysisPipelineError(f"JSON export is missing {field_name}.")
    return value


def _list_field(payload: dict[str, Any], field_name: str) -> list[Any]:
    value = payload.get(field_name)
    if not isinstance(value, list):
        raise AnalysisPipelineError(f"JSON export is missing {field_name}.")
    return value


def _str_field(payload: dict[str, Any], field_name: str) -> str:
    value = payload.get(field_name)
    if not isinstance(value, str):
        raise AnalysisPipelineError(f"JSON export is missing {field_name}.")
    return value


def _completed_run_data(result: AnalysisResult) -> dict[str, Any]:
    export_payload = _json_export_payload(result)
    provider_metadata = _dict_field(export_payload, "provider_metadata")
    analysis_trace = _dict_field(export_payload, "analysis_trace")
    executive_snapshot = _dict_field(export_payload, "executive_snapshot")
    evidence_audit = _list_field(export_payload, "evidence_audit")
    source_register = _list_field(export_payload, "source_register")
    schema_version = _str_field(export_payload, "schema_version")
    generated_at = _str_field(export_payload, "generated_at")

    return {
        "rendered_markdown": result.markdown,
        "json_export": export_payload,
        "run_metadata": {
            "schema_version": schema_version,
            "generated_at": generated_at,
            "provider": provider_metadata.get("provider"),
            "model": provider_metadata.get("model"),
            "prompt_version": provider_metadata.get("prompt_version"),
            "provider_mode": provider_metadata.get("mode"),
        },
        "analysis_trace": analysis_trace,
        "executive_snapshot": executive_snapshot,
        "evidence_audit": evidence_audit,
        "source_register": source_register,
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


async def _read_custom_request_files(
    competitors: UploadFile | None,
    feedback: UploadFile | None,
) -> _CustomRequestFiles:
    try:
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
        return _CustomRequestFiles(
            competitor=competitor_upload,
            feedback=feedback_upload,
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


def _context_field_from_message(message: str) -> str | None:
    lowered = message.lower()
    if "target market" in lowered:
        return "target_market"
    if "platform" in lowered:
        return "platforms"
    if "genre" in lowered:
        return "genre"
    if "audience" in lowered:
        return "audience"
    if "business question" in lowered:
        return "business_question"
    return None


def _upload_field_from_message(message: str) -> str | None:
    lowered = message.lower()
    if "competitor" in lowered:
        return "competitors"
    if "feedback" in lowered or "player-feedback" in lowered:
        return "feedback"
    return None


def _api_error_from_value_error(exc: ValueError) -> _ApiRequestError:
    message = str(exc)
    if "Project/game title is required" in message:
        return _ApiRequestError(
            "project_context",
            "Project/game title is required for custom analysis.",
            status_code=400,
            field="title",
        )
    if "character limit" in message:
        return _ApiRequestError(
            "project_context",
            message,
            status_code=400,
            field=_context_field_from_message(message),
        )
    if "1 MiB upload limit" in message:
        return _ApiRequestError(
            "upload_limit",
            message,
            status_code=413,
            field=_upload_field_from_message(message),
        )
    if "must be UTF-8 encoded" in message:
        return _ApiRequestError(
            "input_recognition",
            message,
            status_code=400,
            field=_upload_field_from_message(message),
        )
    return _ApiRequestError(
        "input_validation",
        message,
        status_code=400,
        field=_upload_field_from_message(message),
    )


def _api_error_from_validation_error(_exc: ValidationError) -> _ApiRequestError:
    return _ApiRequestError(
        "input_validation",
        "The submitted custom input could not be validated.",
        status_code=400,
    )


def _api_error_from_pipeline_error(exc: AnalysisPipelineError) -> _ApiRequestError:
    message = str(exc)
    if "GMI_PROVIDER=openai requires" in message:
        return _ApiRequestError(
            "provider_configuration",
            (
                "The configured provider is unavailable. Check server-side "
                "provider settings and rerun."
            ),
            status_code=500,
        )
    if "OpenAI" in message:
        return _ApiRequestError(
            "provider_execution",
            ("The configured provider could not complete the competitor summary step."),
            status_code=502,
        )
    if "unknown" in message.lower() and "evidence" in message.lower():
        return _ApiRequestError(
            "citation_validation",
            "Citation validation failed; report and export output were not returned.",
            status_code=500,
        )
    if "Evidence audit contained" in message:
        return _ApiRequestError(
            "citation_validation",
            "Citation validation failed; report and export output were not returned.",
            status_code=500,
        )
    return _ApiRequestError(
        "input_validation",
        message,
        status_code=400,
    )


def _api_request_error_response(error: _ApiRequestError) -> JSONResponse:
    return _json_response(
        _error(error.category, error.message, field=error.field),
        status_code=error.status_code,
    )


def create_app(settings: AppSettings | None = None) -> FastAPI:
    """Create the local backend wrapper without requiring credentials."""

    runtime_settings = settings or load_settings(env_file=None)
    backend = FastAPI(
        title="Game Market Intelligence Agent Local Backend",
        version="0.1.0",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )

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
        except (AnalysisPipelineError, json.JSONDecodeError):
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
            request_title = _require_project_title(title)
            request_files = await _read_custom_request_files(competitors, feedback)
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
            request_title = _require_project_title(title)
            request_files = await _read_custom_request_files(competitors, feedback)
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
        except ValueError as exc:
            return _api_request_error_response(_api_error_from_value_error(exc))
        except ValidationError as exc:
            return _api_request_error_response(_api_error_from_validation_error(exc))
        except AnalysisPipelineError as exc:
            return _api_request_error_response(_api_error_from_pipeline_error(exc))

        try:
            return _success(_custom_run_data(result))
        except (AnalysisPipelineError, json.JSONDecodeError):
            return _json_response(
                _error(
                    "invalid_export",
                    "The custom analysis completed but returned an invalid export.",
                ),
                status_code=500,
            )

    return backend


app = create_app()
