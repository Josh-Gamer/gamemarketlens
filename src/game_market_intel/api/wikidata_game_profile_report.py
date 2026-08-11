"""Strict public projection for one exact-QID Wikidata profile report."""

from __future__ import annotations

from typing import Any

from game_market_intel.api.research_report_examples import (
    research_report_run_metadata,
    validated_research_report_export,
)
from game_market_intel.services.research_reports import ResearchReportPipelineError
from game_market_intel.services.selected_wikidata_research_report import (
    SelectedWikidataResearchReportRequest,
    SelectedWikidataResearchReportResult,
)

WIKIDATA_GAME_PROFILE_REPORT_PATH = "/api/research-reports/wikidata-game-profile"


def _invalid_export(message: str) -> ResearchReportPipelineError:
    return ResearchReportPipelineError(message, kind="invalid_export")


def selected_wikidata_research_report_run_data(
    request: SelectedWikidataResearchReportRequest,
    result: SelectedWikidataResearchReportResult,
) -> dict[str, Any]:
    """Cross-check exact selected-match, source, and two-call report parity."""

    export = validated_research_report_export(result.report_result)
    research_object = export.research_object
    source = result.research_source
    if (
        source.wikidata_qid != request.wikidata_qid
        or source.selected_match_id != request.selected_match_id
        or source.aggregation_revision != request.aggregation_revision
        or source.selection_revision != request.selection_revision
    ):
        raise _invalid_export(
            "The Wikidata research source does not match the submitted selection."
        )
    if (
        research_object.canonical_source != "Wikidata"
        or research_object.canonical_source_id != source.wikidata_qid
        or research_object.title != source.title
        or research_object.revision != source.selection_revision
        or str(research_object.canonical_url)
        != f"https://www.wikidata.org/wiki/{source.wikidata_qid}"
    ):
        raise _invalid_export(
            "The Wikidata research object does not match its exact-QID source."
        )
    if len(export.source_records) != 1:
        raise _invalid_export(
            "The Wikidata report must contain exactly one source record."
        )
    source_record = export.source_records[0]
    if (
        source_record.research_object_id != research_object.research_object_id
        or source_record.research_object_revision != research_object.revision
        or source_record.source_family != "identity_official_metadata"
        or source_record.source_type != "wikidata_game_profile"
        or source_record.provider_source_id != source.wikidata_qid
        or str(source_record.canonical_url) != str(research_object.canonical_url)
    ):
        raise _invalid_export(
            "The Wikidata source record does not match its research object."
        )
    metadata = export.provider_metadata
    if (
        metadata.provider != "openai"
        or metadata.mode != "online"
        or metadata.provider_call_count != 2
        or metadata.extractor_prompt_version
        != "openai-research-selected-wikidata-profile-fact-extractor-v1"
    ):
        raise _invalid_export(
            "The Wikidata report did not use the required two-call OpenAI path."
        )
    return {
        "operation": "research_report_wikidata_game_profile_run",
        "research_source": source.model_dump(mode="json"),
        "rendered_markdown": result.report_result.markdown,
        "json_export": export.model_dump(mode="json"),
        "run_metadata": research_report_run_metadata(export),
    }
