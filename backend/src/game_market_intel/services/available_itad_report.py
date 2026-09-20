"""Explicit optional-price acquisition reuses one verified IGDB profile."""

from __future__ import annotations

from dataclasses import replace

from game_market_intel.research_reports.export import (
    render_automatic_research_report_json,
)
from game_market_intel.research_reports.models import ResearchReportResult
from game_market_intel.research_reports.report import (
    render_automatic_research_report as render_research_report_markdown,
)
from game_market_intel.services.selected_igdb_itad_report import (
    SelectedIgdbItadReportService,
    SelectedIgdbItadResult,
    _AcquiredProfile,
)
from game_market_intel.services.selected_igdb_research_report import (
    IgdbGameProfileSource,
    SelectedIgdbResearchReportRequest,
    SelectedIgdbResearchReportResult,
    SelectedIgdbResearchReportService,
)
from game_market_intel.sources.igdb_game_profile import (
    ItadBoundIgdbGameProfile,
    ProjectedIgdbGameProfile,
)
from game_market_intel.sources.itad_prices import ItadSourceError

PARTIAL_PRICE_MESSAGES = {
    "itad_not_configured": (
        "Partial report: ITAD is not configured for this session. "
        "IGDB profile evidence is included; prices are unavailable."
    ),
    "itad_unavailable": (
        "Partial report: ITAD returned no usable price observations. "
        "IGDB profile evidence is included; prices are unavailable."
    ),
    "itad_timeout": (
        "Partial report: ITAD timed out. "
        "IGDB profile evidence is included; prices are unavailable."
    ),
    "itad_rate_limited": (
        "Partial report: ITAD rate-limited this request. "
        "IGDB profile evidence is included; prices are unavailable."
    ),
    "itad_upstream": (
        "Partial report: ITAD could not complete this request. "
        "IGDB profile evidence is included; prices are unavailable."
    ),
}


class _OneProfile:
    def __init__(self, source: IgdbGameProfileSource) -> None:
        self.source = source
        self.profile: ItadBoundIgdbGameProfile | None = None

    async def acquire(self, igdb_id: int) -> ProjectedIgdbGameProfile:
        profile = await self.source.acquire(igdb_id)
        if type(profile) is ItadBoundIgdbGameProfile:
            self.profile = profile
        return profile


def with_price_limitation(
    result: SelectedIgdbResearchReportResult, message: str
) -> SelectedIgdbResearchReportResult:
    report = result.report_result.report
    sections = tuple(
        section.model_copy(
            update={
                "limitation": message
                + (" " + section.limitation if section.limitation else "")
            }
        )
        if section.section_id == "evidence_and_limitations"
        else section
        for section in report.sections
    )
    markdown = render_research_report_markdown(
        report_id=report.report_id,
        research_object=report.research_object,
        source_records=report.source_records,
        facts=report.structured_facts,
        claims=report.report_claims,
        sections=sections,
        top_finding_claim_ids=report.top_finding_claim_ids,
        claim_evidence_audit=report.claim_evidence_audit,
        provider_metadata=report.provider_metadata,
        generated_at=report.generated_at,
    )
    updated = report.model_copy(update={"sections": sections, "markdown": markdown})
    encoded = render_automatic_research_report_json(updated)
    return replace(
        result,
        report_result=ResearchReportResult(
            report=updated, markdown=markdown, json_export=encoded
        ),
    )


async def run_available_itad(
    service: SelectedIgdbItadReportService,
    request: SelectedIgdbResearchReportRequest,
) -> tuple[SelectedIgdbItadResult | SelectedIgdbResearchReportResult, str | None]:
    # Use a private service copy: no shared mutable source/model state is changed.
    import copy

    cached = _OneProfile(service._igdb)
    bounded = copy.copy(service)
    bounded._igdb = cached
    try:
        return await bounded.run(request), None
    except ItadSourceError as error:
        message = PARTIAL_PRICE_MESSAGES.get(error.category)
        if message is None or cached.profile is None:
            raise
        # Only finite source availability failures are recoverable, before any
        # model stage. Identity, malformed responses, cost and auth still stop.
        narrative = await SelectedIgdbResearchReportService(
            _AcquiredProfile(cached.profile),
            service._settings,
            openai_client=service._client,
            provider_factory=service._providers,
            executor=service._executor,
        ).run(request)
        return with_price_limitation(narrative, message), message
