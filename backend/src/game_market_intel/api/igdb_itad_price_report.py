"""Protected DTO assembly and save request for the independent ITAD family."""

from __future__ import annotations

from typing import Any

from game_market_intel.api.igdb_game_profile_report import (
    selected_igdb_research_report_run_data,
)
from game_market_intel.research_reports.itad_price_evidence import build_price_evidence
from game_market_intel.research_reports.published_results import (
    AutomaticReportHistoryLineageRequest,
    AutomaticReportHistorySaveRequest,
    AutomaticReportRunMetadata,
    IgdbItadPriceSnapshotMetadata,
)
from game_market_intel.research_reports.regeneration_descriptors import (
    AutomaticReportRegenerationDescriptor,
    IgdbItadPriceSnapshotDescriptor,
)
from game_market_intel.research_reports.selected_igdb_itad_export import (
    SelectedIgdbItadPriceSnapshotExport,
    render_itad_markdown,
)
from game_market_intel.services.selected_igdb_itad_report import SelectedIgdbItadResult
from game_market_intel.services.selected_igdb_research_report import (
    SelectedIgdbResearchReportRequest,
)
from game_market_intel.sources.itad_projection import ItadBinding


def itad_run_data(
    request: SelectedIgdbResearchReportRequest,
    result: SelectedIgdbItadResult,
) -> tuple[dict[str, Any], IgdbItadPriceSnapshotDescriptor]:
    from game_market_intel.research_reports.models import AutomaticResearchReportExport

    if not isinstance(result.snapshot.binding, ItadBinding):
        raise ValueError("Independent price reports require an IGDB binding.")
    narrative = selected_igdb_research_report_run_data(request, result.narrative)
    report = AutomaticResearchReportExport.model_validate_json(
        result.narrative.report_result.json_export, strict=True
    )
    evidence = build_price_evidence(
        result.snapshot, report.research_object.research_object_id, report.report_id
    )
    outer = SelectedIgdbItadPriceSnapshotExport(
        report=report,
        price_evidence=evidence,
        markdown=render_itad_markdown(report, evidence),
    )
    return {
        "operation": "research_report_igdb_itad_price_snapshot_run",
        "rendered_markdown": outer.markdown,
        "json_export": outer.model_dump(mode="json"),
        "run_metadata": narrative["run_metadata"],
    }, IgdbItadPriceSnapshotDescriptor(
        selected_title=request.selected_title, binding=result.snapshot.binding
    )


def itad_save_request(
    data: dict[str, Any],
    descriptor: AutomaticReportRegenerationDescriptor,
    lineage: AutomaticReportHistoryLineageRequest,
) -> AutomaticReportHistorySaveRequest:
    import json

    if type(descriptor) is not IgdbItadPriceSnapshotDescriptor:
        raise ValueError("Invalid ITAD descriptor.")
    outer = SelectedIgdbItadPriceSnapshotExport.model_validate_json(
        json.dumps(data["json_export"], allow_nan=False), strict=True
    )
    if not isinstance(outer.price_evidence.source.projection.binding, ItadBinding):
        raise ValueError("Independent price reports require an IGDB binding.")
    return AutomaticReportHistorySaveRequest(
        operation="research_report_igdb_itad_price_snapshot_run",
        rendered_markdown=data["rendered_markdown"],
        json_export=outer,
        run_metadata=AutomaticReportRunMetadata.model_validate_json(
            json.dumps(data["run_metadata"], allow_nan=False), strict=True
        ),
        operation_metadata=IgdbItadPriceSnapshotMetadata(
            binding=outer.price_evidence.source.projection.binding
        ),
        regeneration_descriptor=descriptor,
        lineage=lineage,
    )
