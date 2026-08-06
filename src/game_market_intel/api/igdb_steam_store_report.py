"""Strict public projection for the selected IGDB plus Steam Store report."""

from __future__ import annotations

from typing import Any

from game_market_intel.api.research_report_examples import (
    research_report_run_metadata,
    validated_research_report_export,
)
from game_market_intel.services.research_reports import ResearchReportPipelineError
from game_market_intel.services.selected_igdb_steam_research_report import (
    SelectedIgdbSteamResearchReportRequest,
    SelectedIgdbSteamResearchReportResult,
)
from game_market_intel.sources.steam_store_html import (
    SteamStoreHtmlProjectionError,
    validate_steam_store_canonical_url,
)

IGDB_STEAM_STORE_REPORT_PATH = "/api/research-reports/igdb-steam-store-profile"


def _invalid_export(message: str) -> ResearchReportPipelineError:
    return ResearchReportPipelineError(message, kind="invalid_export")


def limited_multi_source_coverage() -> dict[str, Any]:
    """Return the exact stable public G9B coverage projection."""

    return {
        "report_label": "Limited multi-source research report",
        "source_count": 2,
        "collected_dimensions": [
            "identity_and_profile_metadata",
            "official_product_description",
        ],
        "not_collected_dimensions": [
            "player_feedback",
            "competitor_context",
            "recent_official_developments",
            "commercial_market_context",
        ],
        "independent_triangulation": False,
    }


def selected_igdb_steam_research_report_run_data(
    request: SelectedIgdbSteamResearchReportRequest,
    result: SelectedIgdbSteamResearchReportResult,
) -> dict[str, Any]:
    """Cross-check the exact composite and all public report relationships."""

    export = validated_research_report_export(result.report_result)
    research_object = export.research_object
    sources = result.research_sources
    igdb = sources.igdb_game_profile
    steam = sources.steam_store_product_page
    if (
        igdb.source_game_id != request.igdb_id
        or igdb.title != request.selected_title
        or steam.steam_app_id != request.steam_app_id
        or steam.title != request.steam_expected_title
    ):
        raise _invalid_export(
            "The limited report sources do not match the submitted composite."
        )
    if (
        research_object.canonical_source != "IGDB"
        or research_object.canonical_source_id != str(igdb.source_game_id)
        or research_object.title != igdb.title
        or research_object.revision != request.research_object_revision
    ):
        raise _invalid_export(
            "The limited report research object does not match its IGDB identity."
        )
    if len(export.source_records) != 2:
        raise _invalid_export("The limited report must contain exactly two sources.")
    igdb_record, steam_record = export.source_records
    if (
        igdb_record.source_family != "identity_official_metadata"
        or igdb_record.source_type != "igdb_game_profile"
        or igdb_record.provider_source_id != str(igdb.source_game_id)
        or str(igdb_record.canonical_url) != str(research_object.canonical_url)
    ):
        raise _invalid_export("The ordered IGDB Source Record is invalid.")
    if (
        steam_record.source_family != "official_product_page"
        or steam_record.source_type != "steam_store_app_page"
        or steam_record.provider_source_id != str(steam.steam_app_id)
        or str(steam_record.canonical_url) != str(steam.canonical_url)
    ):
        raise _invalid_export("The ordered Steam Store Source Record is invalid.")
    for record in export.source_records:
        if (
            record.research_object_id != research_object.research_object_id
            or record.research_object_revision != research_object.revision
        ):
            raise _invalid_export(
                "A limited report source belongs to another object or revision."
            )
    try:
        validate_steam_store_canonical_url(str(steam.canonical_url), steam.steam_app_id)
    except SteamStoreHtmlProjectionError:
        raise _invalid_export(
            "The Steam Store source canonical URL is invalid."
        ) from None
    source_ids = {record.source_id for record in export.source_records}
    fact_ids = {fact.fact_id for fact in export.structured_facts}
    claim_ids = {claim.claim_id for claim in export.report_claims}
    if any(
        reference.source_id not in source_ids
        for fact in export.structured_facts
        for reference in fact.source_references
    ):
        raise _invalid_export("A limited report fact has an unknown source.")
    if any(
        fact_id not in fact_ids
        for claim in export.report_claims
        for fact_id in claim.fact_ids
    ):
        raise _invalid_export("A limited report claim has an unknown fact.")
    if any(
        row.claim_id not in claim_ids
        or any(value not in fact_ids for value in row.resolved_fact_ids)
        or any(value not in source_ids for value in row.resolved_source_ids)
        for row in export.claim_evidence_audit
    ):
        raise _invalid_export("The limited report citation audit is invalid.")
    metadata = export.provider_metadata
    if (
        metadata.provider != "openai"
        or metadata.mode != "online"
        or metadata.provider_call_count != 2
    ):
        raise _invalid_export(
            "The limited report did not use the required two-call OpenAI path."
        )
    return {
        "operation": "research_report_igdb_steam_store_profile_run",
        "research_sources": sources.model_dump(mode="json"),
        "coverage": limited_multi_source_coverage(),
        "rendered_markdown": result.report_result.markdown,
        "json_export": export.model_dump(mode="json"),
        "run_metadata": research_report_run_metadata(export),
    }
