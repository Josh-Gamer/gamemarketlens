"""Checked-in, offline-only public-result builders for report-history tests."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Literal

from game_market_intel.config import AppSettings
from game_market_intel.research_reports.export import (
    render_automatic_research_report_json,
)
from game_market_intel.research_reports.models import AutomaticResearchReportExport
from game_market_intel.research_reports.published_results import (
    AutomaticReportHistoryLineageRequest,
    AutomaticReportHistorySaveRequest,
    AutomaticReportRunMetadata,
    AutomaticReportSafeOperationMetadata,
    EligibleAutomaticReportOperation,
    IgdbGameProfileOperationMetadata,
    IgdbSteamPlayerFeedbackBrowserOperationMetadata,
    IgdbSteamPlayerFeedbackOperationMetadata,
    IgdbSteamStoreBrowserOperationMetadata,
    IgdbSteamStoreOperationMetadata,
    IgdbWikidataGameProfileOperationMetadata,
    WikidataGameProfileOperationMetadata,
    normalize_legacy_published_automatic_report,
)
from game_market_intel.research_reports.regeneration_descriptors import (
    AutomaticReportRegenerationDescriptor,
    IgdbGameProfileRegenerationDescriptor,
    IgdbMemberSourceReferenceDescriptor,
    IgdbSteamPlayerFeedbackBrowserRegenerationDescriptor,
    IgdbSteamPlayerFeedbackRegenerationDescriptor,
    IgdbSteamStoreBrowserRegenerationDescriptor,
    IgdbSteamStoreRegenerationDescriptor,
    IgdbWikidataGameProfileRegenerationDescriptor,
    WikidataGameProfileRegenerationDescriptor,
    WikidataMemberSourceReferenceDescriptor,
)
from game_market_intel.research_reports.selected_igdb_wikidata_export import (
    G11cSelectionBinding,
    G11cSourceCoverage,
    G11cSourceCoverageItem,
    G11cSourceRevalidation,
    SelectedIgdbWikidataResearchReportJsonExport,
    render_selected_igdb_wikidata_outer_markdown,
)
from game_market_intel.services.research_reports import run_research_report_example

ELIGIBLE_OPERATIONS = (
    "research_report_igdb_game_profile_run",
    "research_report_wikidata_game_profile_run",
    "research_report_igdb_wikidata_game_profile_run",
    "research_report_igdb_steam_store_profile_run",
    "research_report_igdb_steam_store_browser_page_run",
    "research_report_igdb_steam_store_player_feedback_run",
    "research_report_igdb_steam_store_player_feedback_browser_page_run",
)


@lru_cache(maxsize=1)
def _base_report() -> AutomaticResearchReportExport:
    result = run_research_report_example(
        "synthetic-foundation",
        settings=AppSettings.model_validate(
            {
                "GMI_PROVIDER": "mock",
                "GMI_RESEARCH_REPORT_PROVIDER": "mock",
            }
        ),
        clock=lambda: datetime(2026, 8, 1, tzinfo=UTC),
        report_id_factory=lambda: "report-000000000000",
    )
    sources = tuple(
        source.model_copy(
            update={
                "provider_source_id": ("123", "Q456", "570")[index]
                if index < 3
                else source.provider_source_id
            }
        )
        for index, source in enumerate(result.report.source_records)
    )
    report = result.report.model_copy(update={"source_records": sources})
    render_automatic_research_report_json(report)
    return report


def make_report(report_id: str) -> AutomaticResearchReportExport:
    report = _base_report().model_copy(update={"report_id": report_id})
    render_automatic_research_report_json(report)
    return report


def make_request(
    report_id: str,
    *,
    operation: EligibleAutomaticReportOperation = (
        "research_report_igdb_game_profile_run"
    ),
    parent_report_id: str | None = None,
    refinement_kind: Literal["initial", "rerun_same_scope"] = "initial",
    refinement_note: str | None = None,
    combined_publication_mode: Literal[
        "combined", "igdb_partial", "wikidata_partial"
    ] = "combined",
) -> AutomaticReportHistorySaveRequest:
    report = make_report(report_id)
    run_metadata = AutomaticReportRunMetadata(
        schema_version=report.schema_version,
        report_contract_version=report.report_contract_version,
        report_id=report.report_id,
        generated_at=report.generated_at,
        provider=report.provider_metadata.provider,
        provider_mode=report.provider_metadata.mode,
        extractor_model=report.provider_metadata.extractor_model,
        extractor_prompt_version=report.provider_metadata.extractor_prompt_version,
        synthesizer_model=report.provider_metadata.synthesizer_model,
        synthesizer_prompt_version=report.provider_metadata.synthesizer_prompt_version,
        provider_call_count=report.provider_metadata.provider_call_count,
    )
    lineage = AutomaticReportHistoryLineageRequest(
        refinement_kind=refinement_kind,
        parent_report_id=parent_report_id,
        refinement_note=refinement_note,
    )
    if operation == "research_report_igdb_game_profile_run":
        metadata: AutomaticReportSafeOperationMetadata = (
            IgdbGameProfileOperationMetadata(igdb_source_id="123")
        )
    elif operation == "research_report_wikidata_game_profile_run":
        metadata = WikidataGameProfileOperationMetadata(
            wikidata_qid="Q456",
            selected_match_id="gim-111111111111",
            aggregation_revision="agr-222222222222",
            selection_revision=1,
        )
    elif operation == "research_report_igdb_wikidata_game_profile_run":
        binding = _combined_binding()
        coverage = _combined_coverage(report, combined_publication_mode)
        outer_markdown = render_selected_igdb_wikidata_outer_markdown(
            binding, coverage, (), report.markdown
        )
        outer = SelectedIgdbWikidataResearchReportJsonExport(
            selection_binding=binding,
            source_coverage=coverage,
            conflict_groups=(),
            report=report,
            markdown=outer_markdown,
        )
        metadata = IgdbWikidataGameProfileOperationMetadata(
            selected_match_id=binding.selected_match_id,
            aggregation_revision=binding.aggregation_revision,
            selection_revision=binding.selection_revision,
            igdb_source_id=(
                None if combined_publication_mode == "wikidata_partial" else "123"
            ),
            wikidata_qid=(
                None if combined_publication_mode == "igdb_partial" else "Q456"
            ),
            collected_source_count=coverage.collected_source_count,
            publication_mode=coverage.publication_mode,
            conflict_group_count=0,
        )
        return AutomaticReportHistorySaveRequest(
            operation=operation,
            rendered_markdown=outer_markdown,
            json_export=outer,
            run_metadata=run_metadata,
            operation_metadata=metadata,
            regeneration_descriptor=make_descriptor(operation),
            lineage=lineage,
        )
    elif operation == "research_report_igdb_steam_store_profile_run":
        metadata = IgdbSteamStoreOperationMetadata(
            igdb_source_id="123", steam_app_id=570, steam_expected_title="Example"
        )
    elif operation == "research_report_igdb_steam_store_browser_page_run":
        metadata = IgdbSteamStoreBrowserOperationMetadata(
            igdb_source_id="123", steam_app_id=570, steam_expected_title="Example"
        )
    elif operation == "research_report_igdb_steam_store_player_feedback_run":
        metadata = IgdbSteamPlayerFeedbackOperationMetadata(
            igdb_source_id="123",
            steam_app_id=570,
            steam_expected_title="Example",
            collected_language_pair_count=0,
            collected_source_count=2,
            english_status="source_unavailable",
            simplified_chinese_status="source_unavailable",
        )
    else:
        metadata = IgdbSteamPlayerFeedbackBrowserOperationMetadata(
            igdb_source_id="123",
            steam_app_id=570,
            steam_expected_title="Example",
            collected_language_pair_count=0,
            collected_source_count=2,
            english_status="source_unavailable",
            simplified_chinese_status="source_unavailable",
        )
    return AutomaticReportHistorySaveRequest(
        operation=operation,
        rendered_markdown=report.markdown,
        json_export=report,
        run_metadata=run_metadata,
        operation_metadata=metadata,
        regeneration_descriptor=make_descriptor(operation),
        lineage=lineage,
    )


def make_descriptor(
    operation: EligibleAutomaticReportOperation,
) -> AutomaticReportRegenerationDescriptor:
    if operation == "research_report_igdb_game_profile_run":
        return IgdbGameProfileRegenerationDescriptor(
            igdb_id=123,
            selected_title="Example",
            research_object_revision=1,
        )
    if operation == "research_report_wikidata_game_profile_run":
        return WikidataGameProfileRegenerationDescriptor(
            wikidata_qid="Q456",
            selected_title="Example",
            selected_match_id="gim-111111111111",
            aggregation_revision="agr-222222222222",
            selection_revision=1,
            requested_language="en",
        )
    if operation == "research_report_igdb_wikidata_game_profile_run":
        return IgdbWikidataGameProfileRegenerationDescriptor(
            selected_match_id="gim-111111111111",
            selected_title="Example",
            match_classification="strong_match",
            aggregation_revision="agr-222222222222",
            selection_revision=1,
            member_source_references=(
                WikidataMemberSourceReferenceDescriptor(
                    record_id="pir-111111111111",
                    provider_record_id="Q456",
                    selected_record_title="Example",
                ),
                IgdbMemberSourceReferenceDescriptor(
                    record_id="pir-222222222222",
                    provider_record_id=123,
                    selected_record_title="Example",
                ),
            ),
            requested_language="en",
        )
    if operation == "research_report_igdb_steam_store_profile_run":
        return IgdbSteamStoreRegenerationDescriptor(
            igdb_id=123,
            selected_title="Example",
            steam_app_id=570,
            steam_expected_title="Example",
            research_object_revision=1,
        )
    if operation == "research_report_igdb_steam_store_browser_page_run":
        return IgdbSteamStoreBrowserRegenerationDescriptor(
            igdb_id=123,
            selected_title="Example",
            steam_app_id=570,
            steam_expected_title="Example",
            research_object_revision=1,
        )
    if operation == "research_report_igdb_steam_store_player_feedback_run":
        return IgdbSteamPlayerFeedbackRegenerationDescriptor(
            igdb_id=123,
            selected_title="Example",
            steam_app_id=570,
            steam_expected_title="Example",
            research_object_revision=1,
        )
    return IgdbSteamPlayerFeedbackBrowserRegenerationDescriptor(
        igdb_id=123,
        selected_title="Example",
        steam_app_id=570,
        steam_expected_title="Example",
        research_object_revision=1,
    )


def write_exact_v1_bundle(
    storage_root: Path,
    request: AutomaticReportHistorySaveRequest,
    *,
    saved_at: datetime = datetime(2026, 8, 15, tzinfo=UTC),
) -> None:
    """Write one deterministic metadata-v1 bundle without the production writer."""

    candidate = normalize_legacy_published_automatic_report(
        operation=request.operation,
        rendered_markdown=request.rendered_markdown,
        json_export=request.json_export,
        run_metadata=request.run_metadata,
        operation_metadata=request.operation_metadata,
        lineage=request.lineage,
    )
    report_id = candidate.report_id
    scope_sha256 = candidate.scope_sha256
    metadata = {
        "metadata_version": 1,
        "report_id": report_id,
        "operation": candidate.operation,
        "report_family": candidate.report_family,
        "saved_at": _utc_json(saved_at),
        "generated_at": _utc_json(candidate.report.generated_at),
        "public_schema_version": candidate.report.schema_version,
        "report_contract_version": candidate.report.report_contract_version,
        "outer_schema_version": (
            candidate.outer_report.schema_version
            if candidate.outer_report is not None
            else None
        ),
        "research_object": candidate.research_object.model_dump(mode="json"),
        "sources": [item.model_dump(mode="json") for item in candidate.sources],
        "section_statuses": candidate.section_statuses.model_dump(mode="json"),
        "provider": candidate.provider.model_dump(mode="json"),
        "operation_metadata": candidate.operation_metadata.model_dump(mode="json"),
        "lineage": {
            "lineage_version": 1,
            "parent_report_id": None,
            "root_report_id": report_id,
            "generation_number": 0,
            "refinement_kind": "initial",
            "refinement_note": request.lineage.refinement_note,
            "parent_snapshot": None,
            "scope_sha256": scope_sha256,
        },
        "retention": {
            "policy": "global_latest_five",
            "retention_limit": 5,
            "automatic_ttl": False,
            "application_layer_encryption": False,
            "secure_erase_guaranteed": False,
            "deletion_mode": "best_effort_filesystem_delete",
        },
    }
    metadata_bytes = _exact_internal_bytes(metadata)
    artifacts = [
        _artifact("result-metadata.json", "application/json", metadata_bytes),
        _artifact(
            "report.md",
            "text/markdown; charset=utf-8",
            candidate.report_markdown_bytes,
        ),
        _artifact("report.json", "application/json", candidate.report_json_bytes),
    ]
    content_digest = "".join(
        f"{item['filename']}\0{item['media_type']}\0{item['sha256']}\0"
        f"{item['byte_count']}\n"
        for item in artifacts
    ).encode("utf-8")
    manifest = {
        "manifest_version": 1,
        "report_id": report_id,
        "operation": candidate.operation,
        "report_family": candidate.report_family,
        "saved_at": _utc_json(saved_at),
        "generated_at": _utc_json(candidate.report.generated_at),
        "root_report_id": report_id,
        "parent_report_id": None,
        "generation_number": 0,
        "artifacts": artifacts,
        "bundle_content_sha256": hashlib.sha256(content_digest).hexdigest(),
    }
    manifest_bytes = _exact_internal_bytes(manifest)
    index = {
        "index_version": 1,
        "retention_limit": 5,
        "active_records": [
            {
                "report_id": report_id,
                "operation": candidate.operation,
                "report_family": candidate.report_family,
                "saved_at": _utc_json(saved_at),
                "generated_at": _utc_json(candidate.report.generated_at),
                "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
                "manifest_byte_count": len(manifest_bytes),
                "root_report_id": report_id,
                "parent_report_id": None,
                "generation_number": 0,
            }
        ],
    }
    history_root = storage_root / "automatic-reports"
    bundle = history_root / "reports" / report_id
    bundle.mkdir(parents=True)
    (bundle / "result-metadata.json").write_bytes(metadata_bytes)
    (bundle / "report.md").write_bytes(candidate.report_markdown_bytes)
    (bundle / "report.json").write_bytes(candidate.report_json_bytes)
    (bundle / "manifest.json").write_bytes(manifest_bytes)
    (history_root / "index.json").write_bytes(_exact_internal_bytes(index))


def _artifact(filename: str, media_type: str, payload: bytes) -> dict[str, object]:
    return {
        "filename": filename,
        "media_type": media_type,
        "sha256": hashlib.sha256(payload).hexdigest(),
        "byte_count": len(payload),
    }


def _exact_internal_bytes(value: dict[str, object]) -> bytes:
    return (
        json.dumps(
            value,
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
            allow_nan=False,
        )
        + "\n"
    ).encode("utf-8", "strict")


def _utc_json(value: datetime) -> str:
    text = value.isoformat()
    return text[:-6] + "Z" if text.endswith("+00:00") else text


def _combined_binding() -> G11cSelectionBinding:
    return G11cSelectionBinding(
        selected_match_id="gim-111111111111",
        selected_title="Example",
        match_classification="strong_match",
        aggregation_revision="agr-222222222222",
        selection_revision=1,
        source_revalidation_status=(
            G11cSourceRevalidation(provider="wikidata", status="revalidated"),
            G11cSourceRevalidation(provider="igdb", status="revalidated"),
        ),
        fresh_cross_source_relation="revalidated",
    )


def _combined_coverage(
    report: AutomaticResearchReportExport,
    mode: Literal["combined", "igdb_partial", "wikidata_partial"],
) -> G11cSourceCoverage:
    collected: Literal[1, 2]
    collected = 2 if mode == "combined" else 1
    wikidata_collected = mode != "igdb_partial"
    igdb_collected = mode != "wikidata_partial"
    return G11cSourceCoverage(
        collected_source_count=collected,
        publication_mode=mode,
        sources=(
            G11cSourceCoverageItem(
                provider="wikidata",
                status="collected" if wikidata_collected else "unavailable",
                source_id=report.source_records[1].source_id
                if wikidata_collected
                else None,
                source_error_code=None if wikidata_collected else "source_upstream",
                explanation="Collected exact Wikidata source."
                if wikidata_collected
                else "Wikidata source was unavailable.",
            ),
            G11cSourceCoverageItem(
                provider="igdb",
                status="collected" if igdb_collected else "unavailable",
                source_id=report.source_records[0].source_id
                if igdb_collected
                else None,
                source_error_code=None if igdb_collected else "source_upstream",
                explanation="Collected exact IGDB source."
                if igdb_collected
                else "IGDB source was unavailable.",
            ),
        ),
    )
