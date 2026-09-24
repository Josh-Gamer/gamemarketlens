"""Strict joint publication through the existing immutable report candidate."""

from __future__ import annotations

from collections import Counter
from typing import Literal

from game_market_intel.research_reports.joint_contract import (
    JointDescriptor,
    Stream,
    digest,
)
from game_market_intel.research_reports.joint_report import (
    JointOperationMetadata,
    JointReportExport,
    JointRunMetadata,
    JointSectionStatusSummary,
)
from game_market_intel.research_reports.models import SourceFamily
from game_market_intel.research_reports.published_results import (
    AutomaticReportHistorySaveRequest,
    AutomaticReportProviderSummary,
    AutomaticReportResearchObjectSummary,
    AutomaticReportSourceSummary,
    PersistedAutomaticReportCandidate,
    PublishedAutomaticReportValidationError,
    _canonical_markdown_bytes,
    canonical_public_json_bytes,
)
from game_market_intel.research_reports.regeneration_descriptors import (
    regeneration_scope_sha256,
)

FAMILIES: dict[
    Stream, SourceFamily | Literal["price_snapshot", "professional_critic"]
] = {
    "igdb": "identity_official_metadata",
    "wikidata": "identity_official_metadata",
    "steam_store": "official_product_page",
    "steam_reviews": "player_feedback",
    "opencritic": "professional_critic",
    "itad": "price_snapshot",
}


def joint_run_metadata(outer: JointReportExport) -> JointRunMetadata:
    provider = outer.report.provider_metadata
    return JointRunMetadata(
        report_id=outer.report.report_id,
        generated_at=outer.report.generated_at,
        provider=provider.provider,
        provider_mode=provider.mode,
        extractor_model=provider.extractor_model,
        extractor_prompt_version=provider.extractor_prompt_version,
        synthesizer_model=provider.synthesizer_model,
        synthesizer_prompt_version=provider.synthesizer_prompt_version,
        provider_call_count=provider.provider_call_count,
    )


def normalize_joint_publication(
    request: AutomaticReportHistorySaveRequest,
) -> PersistedAutomaticReportCandidate:
    outer, metadata, descriptor = (
        request.json_export,
        request.operation_metadata,
        request.regeneration_descriptor,
    )
    if (
        type(outer) is not JointReportExport
        or type(metadata) is not JointOperationMetadata
        or type(descriptor) is not JointDescriptor
        or type(request.run_metadata) is not JointRunMetadata
        or request.operation != descriptor.operation
        or descriptor != outer.descriptor
        or metadata.scope_sha256 != descriptor.scope.sha256
        or outer.report.report_id != "report-" + digest(str(metadata.run_id))[:12]
        or any(
            outcome.binding_reference != str(metadata.manifest_id)
            for outcome in outer.outcomes
        )
        or request.rendered_markdown != outer.markdown
        or request.run_metadata != joint_run_metadata(outer)
    ):
        raise PublishedAutomaticReportValidationError("Invalid joint publication.")
    outer = JointReportExport.model_validate_json(
        outer.model_dump_json(),
        strict=True,
    )
    raw = canonical_public_json_bytes(outer)
    if len(raw) > 1_048_576:
        raise PublishedAutomaticReportValidationError("Joint artifact exceeds limit.")
    counts = Counter(section.status for section in outer.report.sections)
    return PersistedAutomaticReportCandidate(
        report_id=outer.report.report_id,
        operation=descriptor.operation,
        report_family=descriptor.report_family,
        report=outer.report,
        outer_report=outer,
        run_metadata=request.run_metadata,
        operation_metadata=metadata,
        regeneration_descriptor=descriptor,
        lineage_request=request.lineage,
        research_object=AutomaticReportResearchObjectSummary.model_validate(
            outer.report.research_object.model_dump(exclude={"canonical_url"}),
        ),
        sources=tuple(
            AutomaticReportSourceSummary(
                source_id=source.source_id,
                source_family=FAMILIES[source.stream],
                source_type="joint_" + source.stream + "_v1",
                provider_source_id=source.provider_source_id,
                language=source.language,
                platform=source.platform,
                region=source.region,
            )
            for source in outer.report.source_records
        ),
        section_statuses=JointSectionStatusSummary(
            available=counts["available"],
            insufficient_evidence=counts["insufficient_evidence"],
            not_collected=counts["not_collected"],
            source_unavailable=counts["source_unavailable"],
            conflicting_sources=counts["conflicting_sources"],
        ),
        provider=AutomaticReportProviderSummary.model_validate(
            outer.report.provider_metadata.model_dump(),
        ),
        scope_sha256=regeneration_scope_sha256(descriptor),
        report_markdown_bytes=_canonical_markdown_bytes(outer.markdown),
        report_json_bytes=raw,
    )
