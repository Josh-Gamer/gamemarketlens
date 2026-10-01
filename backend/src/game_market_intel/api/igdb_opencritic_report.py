"""Protected DTO assembly for the independent professional critic family."""

from __future__ import annotations

import json
from typing import Any

from game_market_intel.api.igdb_game_profile_report import (
    selected_igdb_research_report_run_data,
)
from game_market_intel.research_reports.models import AutomaticResearchReportExport
from game_market_intel.research_reports.opencritic_evidence import build_critic_evidence
from game_market_intel.research_reports.published_results import (
    AutomaticReportHistoryLineageRequest,
    AutomaticReportHistorySaveRequest,
    AutomaticReportRunMetadata,
    IgdbOpenCriticMetadata,
)
from game_market_intel.research_reports.regeneration_descriptors import (
    AutomaticReportRegenerationDescriptor,
    IgdbOpenCriticDescriptor,
)
from game_market_intel.research_reports.selected_igdb_opencritic_export import (
    SelectedIgdbOpenCriticExport,
    render_opencritic_markdown,
)
from game_market_intel.services.selected_igdb_opencritic_report import (
    SelectedIgdbOpenCriticResult,
)
from game_market_intel.services.selected_igdb_research_report import (
    SelectedIgdbResearchReportRequest,
)
from game_market_intel.sources.opencritic_critic import OpenCriticBinding


def opencritic_run_data(
    request: SelectedIgdbResearchReportRequest,
    result: SelectedIgdbOpenCriticResult,
) -> tuple[dict[str, Any], IgdbOpenCriticDescriptor]:
    if not isinstance(result.snapshot.binding, OpenCriticBinding):
        raise ValueError("Independent critic reports require an IGDB binding.")
    narrative = selected_igdb_research_report_run_data(request, result.narrative)
    report = AutomaticResearchReportExport.model_validate_json(
        result.narrative.report_result.json_export, strict=True
    )
    evidence = build_critic_evidence(
        result.snapshot,
        result.selection,
        report.research_object.research_object_id,
        report.report_id,
    )
    outer = SelectedIgdbOpenCriticExport(
        report=report,
        critic_evidence=evidence,
        markdown=render_opencritic_markdown(report, evidence),
    )
    return {
        "operation": "research_report_igdb_opencritic_critic_evidence_run",
        "rendered_markdown": outer.markdown,
        "json_export": outer.model_dump(mode="json"),
        "run_metadata": narrative["run_metadata"],
    }, IgdbOpenCriticDescriptor(
        selected_title=request.selected_title, binding=result.snapshot.binding
    )


def opencritic_save_request(
    data: dict[str, Any],
    descriptor: AutomaticReportRegenerationDescriptor,
    lineage: AutomaticReportHistoryLineageRequest,
) -> AutomaticReportHistorySaveRequest:
    if type(descriptor) is not IgdbOpenCriticDescriptor:
        raise ValueError("Invalid critic descriptor.")
    outer = SelectedIgdbOpenCriticExport.model_validate_json(
        json.dumps(data["json_export"], allow_nan=False), strict=True
    )
    if not isinstance(
        outer.critic_evidence.source.projection.binding, OpenCriticBinding
    ):
        raise ValueError("Independent critic reports require an IGDB binding.")
    return AutomaticReportHistorySaveRequest(
        operation="research_report_igdb_opencritic_critic_evidence_run",
        rendered_markdown=data["rendered_markdown"],
        json_export=outer,
        run_metadata=AutomaticReportRunMetadata.model_validate_json(
            json.dumps(data["run_metadata"], allow_nan=False), strict=True
        ),
        operation_metadata=IgdbOpenCriticMetadata(
            binding=outer.critic_evidence.source.projection.binding
        ),
        regeneration_descriptor=descriptor,
        lineage=lineage,
    )
