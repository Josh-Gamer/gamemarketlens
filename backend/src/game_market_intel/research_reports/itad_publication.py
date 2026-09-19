"""Validate the independent outer artifact using the existing IGDB trust boundary."""

from __future__ import annotations

from dataclasses import replace

from game_market_intel.research_reports.published_results import (
    AutomaticReportHistorySaveRequest,
    AutomaticReportSourceSummary,
    IgdbGameProfileOperationMetadata,
    IgdbItadPriceSnapshotMetadata,
    PersistedAutomaticReportCandidate,
    PublishedAutomaticReportValidationError,
    _canonical_markdown_bytes,
    _normalize_published_automatic_report,
    canonical_public_json_bytes,
)
from game_market_intel.research_reports.regeneration_descriptors import (
    IgdbGameProfileRegenerationDescriptor,
    IgdbItadPriceSnapshotDescriptor,
    regeneration_scope_sha256,
)
from game_market_intel.research_reports.selected_igdb_itad_export import (
    SelectedIgdbItadPriceSnapshotExport,
)


def normalize_itad_publication(
    request: AutomaticReportHistorySaveRequest,
) -> PersistedAutomaticReportCandidate:
    outer, metadata, descriptor = (
        request.json_export,
        request.operation_metadata,
        request.regeneration_descriptor,
    )
    if (
        type(outer) is not SelectedIgdbItadPriceSnapshotExport
        or type(metadata) is not IgdbItadPriceSnapshotMetadata
        or type(descriptor) is not IgdbItadPriceSnapshotDescriptor
        or metadata.binding != outer.price_evidence.source.projection.binding
        or descriptor.binding != metadata.binding
        or descriptor.selected_title != outer.report.research_object.title
        or request.rendered_markdown != outer.markdown
    ):
        raise PublishedAutomaticReportValidationError("Invalid ITAD publication.")
    # Revalidate any forged nested model/copy and deterministic evidence/Markdown.
    outer = SelectedIgdbItadPriceSnapshotExport.model_validate_json(
        outer.model_dump_json(), strict=True
    )
    binding = metadata.binding
    base = _normalize_published_automatic_report(
        AutomaticReportHistorySaveRequest(
            operation="research_report_igdb_game_profile_run",
            rendered_markdown=outer.report.markdown,
            json_export=outer.report,
            run_metadata=request.run_metadata,
            operation_metadata=IgdbGameProfileOperationMetadata(
                igdb_source_id=str(binding.igdb_id)
            ),
            regeneration_descriptor=IgdbGameProfileRegenerationDescriptor(
                igdb_id=binding.igdb_id,
                selected_title=descriptor.selected_title,
                research_object_revision=binding.selection_revision,
            ),
            lineage=request.lineage,
        )
    )
    raw = canonical_public_json_bytes(outer)
    if len(raw) > 1_048_576:
        raise PublishedAutomaticReportValidationError("ITAD artifact exceeds limit.")
    source = outer.price_evidence.source
    return replace(
        base,
        operation=request.operation,
        report_family="igdb_itad_price_snapshot",
        outer_report=outer,
        operation_metadata=metadata,
        regeneration_descriptor=descriptor,
        scope_sha256=regeneration_scope_sha256(descriptor),
        report_markdown_bytes=_canonical_markdown_bytes(outer.markdown),
        report_json_bytes=raw,
        sources=base.sources
        + (
            AutomaticReportSourceSummary(
                source_id=source.source_id,
                source_family="price_snapshot",
                source_type=source.source_type,
                provider_source_id=binding.itad_id,
                platform=binding.platform,
                region=binding.country,
            ),
        ),
    )
