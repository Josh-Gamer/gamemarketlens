"""Strict public projection for one selected IGDB game-profile report."""

from __future__ import annotations

from typing import Any

from game_market_intel.api.research_report_examples import (
    research_report_run_metadata,
    validated_research_report_export,
)
from game_market_intel.services.research_reports import ResearchReportPipelineError
from game_market_intel.services.selected_igdb_research_report import (
    SelectedIgdbResearchReportRequest,
    SelectedIgdbResearchReportResult,
)

IGDB_GAME_PROFILE_REPORT_PATH = "/api/research-reports/igdb-game-profile"


def _invalid_export(message: str) -> ResearchReportPipelineError:
    return ResearchReportPipelineError(message, kind="invalid_export")


def selected_igdb_research_report_run_data(
    request: SelectedIgdbResearchReportRequest,
    result: SelectedIgdbResearchReportResult,
) -> dict[str, Any]:
    """Cross-check every selected-source binding before returning public data."""

    export = validated_research_report_export(result.report_result)
    research_object = export.research_object
    source = result.research_source
    if (
        source.source_game_id != request.igdb_id
        or source.title != request.selected_title
    ):
        raise _invalid_export(
            "The selected-game research source does not match the submitted selection."
        )
    if (
        research_object.canonical_source != "IGDB"
        or research_object.canonical_source_id != str(source.source_game_id)
        or research_object.title != source.title
        or research_object.revision != request.research_object_revision
    ):
        raise _invalid_export(
            "The selected-game research object does not match its IGDB source."
        )
    if len(export.source_records) != 1:
        raise _invalid_export(
            "The selected-game report must contain exactly one IGDB source record."
        )
    source_record = export.source_records[0]
    if (
        source_record.research_object_id != research_object.research_object_id
        or source_record.research_object_revision != research_object.revision
        or source_record.source_family != "identity_official_metadata"
        or source_record.source_type != "igdb_game_profile"
        or source_record.provider_source_id != research_object.canonical_source_id
        or str(source_record.canonical_url) != str(research_object.canonical_url)
    ):
        raise _invalid_export(
            "The selected-game source record does not match its research object."
        )
    metadata = export.provider_metadata
    if (
        metadata.provider != "openai"
        or metadata.mode != "online"
        or metadata.provider_call_count != 2
    ):
        raise _invalid_export(
            "The selected-game report did not use the required two-call OpenAI path."
        )
    export_payload = export.model_dump(mode="json")
    return {
        "operation": "research_report_igdb_game_profile_run",
        "research_source": source.model_dump(mode="json"),
        "rendered_markdown": result.report_result.markdown,
        "json_export": export_payload,
        "run_metadata": research_report_run_metadata(export),
    }
