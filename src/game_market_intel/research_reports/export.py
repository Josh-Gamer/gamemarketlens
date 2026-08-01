"""Strict JSON rendering for the isolated automatic-report schema."""

from pydantic import ValidationError

from game_market_intel.research_reports.ids import (
    create_claim_id,
    create_fact_id,
    create_research_object_id,
)
from game_market_intel.research_reports.models import (
    AutomaticResearchReportExport,
    ClaimDraft,
    FactDraft,
    ResearchObjectInput,
)
from game_market_intel.research_reports.validation import (
    GENERAL_REPORT_SECTION_CONTRACT,
    derive_top_finding_claim_ids,
    validate_claim_evidence_audit,
)


class ResearchReportExportError(ValueError):
    """The automatic report could not cross its publication boundary."""


def _validate_publication_contract(report: AutomaticResearchReportExport) -> None:
    research_object_input = ResearchObjectInput.model_validate(
        report.research_object.model_dump(exclude={"research_object_id"})
    )
    if report.research_object.research_object_id != create_research_object_id(
        research_object_input
    ):
        raise ResearchReportExportError("The trusted research-object ID is invalid.")

    for fact in report.structured_facts:
        fact_draft = FactDraft.model_validate(
            fact.model_dump(
                exclude={
                    "fact_id",
                    "research_object_id",
                    "research_object_revision",
                }
            )
        )
        if fact.fact_id != create_fact_id(report.research_object, fact_draft):
            raise ResearchReportExportError("A trusted fact ID is invalid.")
    for claim in report.report_claims:
        claim_draft = ClaimDraft.model_validate(
            claim.model_dump(
                exclude={
                    "claim_id",
                    "research_object_id",
                    "research_object_revision",
                    "section_id",
                }
            )
        )
        if claim.claim_id != create_claim_id(
            report.research_object,
            claim.section_id,
            claim_draft,
        ):
            raise ResearchReportExportError("A trusted claim ID is invalid.")

    canonical_sources = {
        (str(source.canonical_url), source.provider_source_id)
        for source in report.source_records
    }
    if len(canonical_sources) != len(report.source_records):
        raise ResearchReportExportError(
            "The automatic report contains duplicate canonical sources."
        )

    expected_sections = tuple(
        (definition.section_id, definition.title)
        for definition in GENERAL_REPORT_SECTION_CONTRACT
    )
    actual_sections = tuple(
        (section.section_id, section.title) for section in report.sections
    )
    if actual_sections != expected_sections:
        raise ResearchReportExportError(
            "The automatic report section contract is invalid."
        )

    claim_ids_by_section: dict[str, list[str]] = {
        section.section_id: [] for section in report.sections
    }
    for claim in report.report_claims:
        claim_ids_by_section[claim.section_id].append(claim.claim_id)
    for section in report.sections:
        if section.claim_ids != tuple(claim_ids_by_section[section.section_id]):
            raise ResearchReportExportError(
                "The automatic report section claim expansion is invalid."
            )

    if report.top_finding_claim_ids != derive_top_finding_claim_ids(
        report.report_claims
    ):
        raise ResearchReportExportError(
            "The automatic report top-finding expansion is invalid."
        )
    validate_claim_evidence_audit(
        report.research_object,
        report.source_records,
        report.structured_facts,
        report.report_claims,
        report.claim_evidence_audit,
    )


def render_automatic_research_report_json(
    report: AutomaticResearchReportExport,
) -> str:
    try:
        validated = AutomaticResearchReportExport.model_validate(
            report.model_dump(mode="python")
        )
        _validate_publication_contract(validated)
        return validated.model_dump_json(indent=2) + "\n"
    except (ValidationError, ValueError, TypeError):
        raise ResearchReportExportError(
            "The automatic research report export is invalid."
        ) from None
