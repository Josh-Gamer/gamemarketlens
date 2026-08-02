"""Display-safe API projection for checked-in automatic-report examples."""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

from pydantic import ValidationError

from game_market_intel.research_report_examples import (
    RESEARCH_REPORT_EXAMPLES,
    ResearchReportExamplePack,
)
from game_market_intel.research_reports.models import (
    AutomaticResearchReportExport,
    ResearchReportResult,
)
from game_market_intel.services.research_reports import ResearchReportPipelineError

RESEARCH_REPORT_EXAMPLES_PATH = "/api/research-report-examples"
RESEARCH_REPORT_EXAMPLE_RUN_PATH = "/api/research-report-examples/{example_id}/run"
MAX_RESEARCH_REPORT_API_RESPONSE_BYTES = 1_048_576


def research_report_example_summary(
    example: ResearchReportExamplePack,
) -> dict[str, str]:
    """Return only the registry-owned display-safe example fields."""

    return {
        "id": example.example_id,
        "label": example.label,
        "description": example.description,
        "disclosure": example.disclosure,
    }


def research_report_example_catalogue_data() -> dict[str, Any]:
    """Project the registry without loading packet or provider material."""

    return {
        "operation": "research_report_example_list",
        "examples": [
            research_report_example_summary(example)
            for example in RESEARCH_REPORT_EXAMPLES
        ],
    }


def find_research_report_example(
    example_id: str,
) -> ResearchReportExamplePack | None:
    """Resolve one public example ID without exposing registry paths."""

    return next(
        (
            example
            for example in RESEARCH_REPORT_EXAMPLES
            if example.example_id == example_id
        ),
        None,
    )


def _invalid_export(message: str) -> ResearchReportPipelineError:
    return ResearchReportPipelineError(message, kind="invalid_export")


def validated_research_report_export(
    result: ResearchReportResult,
) -> AutomaticResearchReportExport:
    try:
        payload: Any = json.loads(result.json_export)
    except (json.JSONDecodeError, TypeError, UnicodeError):
        raise _invalid_export(
            "The automatic-report JSON export could not be parsed safely."
        ) from None
    if not isinstance(payload, dict):
        raise _invalid_export("The automatic-report JSON export must be an object.")
    try:
        export = AutomaticResearchReportExport.model_validate(payload)
    except ValidationError:
        raise _invalid_export(
            "The automatic-report JSON export failed contract validation."
        ) from None

    exported_payload = export.model_dump(mode="json")
    result_payload = result.report.model_dump(mode="json")
    if exported_payload != result_payload:
        raise _invalid_export(
            "The automatic-report JSON export does not match the completed report."
        )
    if result.markdown != export.markdown or result.markdown != result.report.markdown:
        raise _invalid_export(
            "The automatic-report Markdown does not match the completed report."
        )
    return export


def research_report_run_metadata(
    export: AutomaticResearchReportExport,
) -> dict[str, Any]:
    """Project run metadata identically for checked-in and selected-game results."""

    export_payload = export.model_dump(mode="json")
    metadata = export.provider_metadata
    return {
        "schema_version": export.schema_version,
        "report_contract_version": export.report_contract_version,
        "report_id": export.report_id,
        "generated_at": export_payload["generated_at"],
        "provider": metadata.provider,
        "provider_mode": metadata.mode,
        "extractor_model": metadata.extractor_model,
        "extractor_prompt_version": metadata.extractor_prompt_version,
        "synthesizer_model": metadata.synthesizer_model,
        "synthesizer_prompt_version": metadata.synthesizer_prompt_version,
        "provider_call_count": metadata.provider_call_count,
    }


def research_report_example_run_data(
    example: ResearchReportExamplePack,
    result: ResearchReportResult,
) -> dict[str, Any]:
    """Validate and assemble one current-response-only public API result."""

    export = validated_research_report_export(result)
    export_payload = export.model_dump(mode="json")
    return {
        "operation": "research_report_example_run",
        "example": research_report_example_summary(example),
        "rendered_markdown": result.markdown,
        "json_export": export_payload,
        "run_metadata": research_report_run_metadata(export),
    }


def projected_success_envelope_size(data: Mapping[str, Any]) -> int:
    """Return the compact UTF-8 size of the successful public envelope."""

    try:
        serialized = json.dumps(
            {"data": data, "warnings": [], "errors": []},
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        )
        return len(serialized.encode("utf-8", "strict"))
    except (TypeError, ValueError, UnicodeError):
        return MAX_RESEARCH_REPORT_API_RESPONSE_BYTES + 1
