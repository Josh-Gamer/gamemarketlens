"""Strict outer export for the G11C combined/partial profile report."""

from __future__ import annotations

from typing import Any

from game_market_intel.api.research_report_examples import (
    research_report_run_metadata,
    validated_research_report_export,
)
from game_market_intel.research_reports import (
    selected_igdb_wikidata_export as _combined_export,
)
from game_market_intel.research_reports.selected_igdb_wikidata_export import (
    render_selected_igdb_wikidata_outer_markdown,
)
from game_market_intel.services.research_reports import ResearchReportPipelineError
from game_market_intel.services.selected_igdb_wikidata_research_report import (
    SelectedIgdbWikidataResearchReportRequest,
    SelectedIgdbWikidataResearchReportResult,
)

SelectedIgdbWikidataResearchReportJsonExport = (
    _combined_export.SelectedIgdbWikidataResearchReportJsonExport
)

IGDB_WIKIDATA_GAME_PROFILE_REPORT_PATH = (
    "/api/research-reports/igdb-wikidata-game-profile"
)


def _invalid_export(message: str) -> ResearchReportPipelineError:
    return ResearchReportPipelineError(message, kind="invalid_export")


def selected_igdb_wikidata_research_report_run_data(
    request: SelectedIgdbWikidataResearchReportRequest,
    result: SelectedIgdbWikidataResearchReportResult,
) -> dict[str, Any]:
    """Validate selection/source/conflict/two-call parity before publication."""

    report = validated_research_report_export(result.report_result)
    binding = result.selection_binding
    if (
        binding.selected_match_id != request.selected_match_id
        or binding.selected_title != request.selected_title
        or binding.match_classification != request.match_classification
        or binding.aggregation_revision != request.aggregation_revision
        or binding.selection_revision != request.selection_revision
    ):
        raise _invalid_export("The G11C selection binding does not match the request.")
    research_object = report.research_object
    if (
        research_object.title != request.selected_title
        or research_object.canonical_source != "Provider-neutral selected game identity"
        or research_object.canonical_source_id != request.selected_match_id
        or research_object.revision != request.selection_revision
        or str(research_object.canonical_url)
        != f"https://www.wikidata.org/wiki/{request.wikidata_member.provider_record_id}"
    ):
        raise _invalid_export("The G11C provider-neutral research object is invalid.")
    source_types = tuple(source.source_type for source in report.source_records)
    expected_types = {
        "combined": ("igdb_game_profile", "wikidata_game_profile"),
        "igdb_partial": ("igdb_game_profile",),
        "wikidata_partial": ("wikidata_game_profile",),
    }[result.source_coverage.publication_mode]
    if source_types != expected_types:
        raise _invalid_export("The G11C source-record order or coverage is invalid.")
    if any(
        source.research_object_id != research_object.research_object_id
        or source.research_object_revision != research_object.revision
        for source in report.source_records
    ):
        raise _invalid_export("A G11C source record is bound to another object.")
    coverage_ids = tuple(
        item.source_id
        for item in result.source_coverage.sources
        if item.status == "collected"
    )
    if coverage_ids != tuple(source.source_id for source in report.source_records):
        raise _invalid_export("The G11C source coverage does not match the report.")

    facts_by_group: dict[str, list[Any]] = {}
    for fact in report.structured_facts:
        if fact.conflict_group is not None:
            facts_by_group.setdefault(fact.conflict_group, []).append(fact)
    if set(facts_by_group) != {
        group.conflict_group_id for group in result.conflict_groups
    }:
        raise _invalid_export("The G11C conflict group expansion is invalid.")
    for group in result.conflict_groups:
        facts = facts_by_group[group.conflict_group_id]
        if len(facts) != 2:
            raise _invalid_export("A G11C conflict group must tag exactly two facts.")
        observed = {
            (observation.source_id, observation.locator)
            for observation in group.observations
        }
        references = {
            (reference.source_id, reference.locator)
            for fact in facts
            for reference in fact.source_references
        }
        if not observed.issubset(references):
            raise _invalid_export("A G11C conflict locator is not fact-authoritative.")
    metadata = report.provider_metadata
    if (
        metadata.provider != "openai"
        or metadata.mode != "online"
        or metadata.provider_call_count != 2
        or metadata.extractor_prompt_version
        != "openai-research-selected-igdb-wikidata-profile-fact-extractor-v1"
    ):
        raise _invalid_export("The G11C report did not use the exact two-call path.")

    markdown = render_selected_igdb_wikidata_outer_markdown(
        binding,
        result.source_coverage,
        result.conflict_groups,
        result.report_result.markdown,
    )
    export = SelectedIgdbWikidataResearchReportJsonExport(
        selection_binding=binding,
        source_coverage=result.source_coverage,
        conflict_groups=result.conflict_groups,
        report=report,
        markdown=markdown,
    )
    return {
        "operation": "research_report_igdb_wikidata_game_profile_run",
        "rendered_markdown": markdown,
        "json_export": export.model_dump(mode="json"),
        "run_metadata": research_report_run_metadata(report),
    }
