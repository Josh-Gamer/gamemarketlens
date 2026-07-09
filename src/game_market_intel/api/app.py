"""Local-only FastAPI wrapper over the existing example-pack service path."""

from __future__ import annotations

import json
from typing import Any, Literal

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from game_market_intel.config import AppSettings, load_settings
from game_market_intel.examples import (
    EXAMPLE_PACKS,
    ExamplePack,
    get_example_pack_by_cli_id,
    run_example_pack_analysis,
)
from game_market_intel.models import AnalysisResult
from game_market_intel.services.analysis import AnalysisPipelineError

type ErrorCategory = Literal[
    "unknown_example_id",
    "analysis_failed",
    "invalid_export",
    "unexpected_internal",
]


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


def _run_data(example_pack: ExamplePack, result: AnalysisResult) -> dict[str, Any]:
    export_payload = _json_export_payload(result)
    provider_metadata = _dict_field(export_payload, "provider_metadata")
    analysis_trace = _dict_field(export_payload, "analysis_trace")
    executive_snapshot = _dict_field(export_payload, "executive_snapshot")
    evidence_audit = _list_field(export_payload, "evidence_audit")
    source_register = _list_field(export_payload, "source_register")
    schema_version = _str_field(export_payload, "schema_version")
    generated_at = _str_field(export_payload, "generated_at")

    return {
        "example": _example_summary(example_pack),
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
                "capabilities": ["examples_catalogue", "example_run"],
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

    return backend


app = create_app()
