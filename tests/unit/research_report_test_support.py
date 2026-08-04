"""Shared checked-in inputs for automatic-report contract tests."""

from pathlib import Path

from game_market_intel.research_report_examples import get_research_report_example
from game_market_intel.research_reports.models import (
    ClaimDraft,
    ClaimEvidenceAuditRow,
    FactExtractionContent,
    ReportClaim,
    ReportSection,
    ReportSectionDraft,
    ReportSynthesisContent,
    ResearchObject,
    ResearchSourcePacket,
    SourceRecord,
    StructuredFact,
    ValidatedSourceMaterial,
)
from game_market_intel.research_reports.packets import (
    load_research_source_packet,
    normalize_research_packet,
)
from game_market_intel.research_reports.synthesis import (
    ReportFactSelectionPlan,
    build_report_projection_inventory,
    project_report_fact_selection,
)
from game_market_intel.research_reports.validation import (
    GENERAL_REPORT_SECTION_CONTRACT,
    build_claim_evidence_audit,
    validate_fact_extraction,
    validate_report_synthesis,
)

ROOT = Path(__file__).resolve().parents[2]
EXAMPLE_ROOT = ROOT / "data" / "research_reports" / "examples" / "synthetic_foundation"
SOURCE_PACKET_PATH = EXAMPLE_ROOT / "source_packet.json"
FACT_FIXTURE_PATH = EXAMPLE_ROOT / "fixture_fact_extraction.json"
SELECTION_FIXTURE_PATH = EXAMPLE_ROOT / "fixture_primary_fact_selection.json"


def load_packet() -> ResearchSourcePacket:
    return load_research_source_packet(SOURCE_PACKET_PATH)


def load_normalized() -> tuple[ResearchObject, tuple[ValidatedSourceMaterial, ...]]:
    return normalize_research_packet(load_packet())


def load_extraction() -> FactExtractionContent:
    return FactExtractionContent.model_validate_json(
        FACT_FIXTURE_PATH.read_text(encoding="utf-8")
    )


def load_selection() -> ReportFactSelectionPlan:
    return ReportFactSelectionPlan.model_validate_json(
        SELECTION_FIXTURE_PATH.read_text(encoding="utf-8")
    )


def load_synthesis() -> ReportSynthesisContent:
    research_object, materials = load_normalized()
    facts = validate_fact_extraction(research_object, materials, load_extraction())
    source_records = tuple(material.source_record for material in materials)
    inventory = build_report_projection_inventory(
        research_object,
        source_records,
        facts,
        get_research_report_example("synthetic-foundation").report_coverage,
        GENERAL_REPORT_SECTION_CONTRACT,
    )
    return project_report_fact_selection(
        inventory,
        load_selection(),
        GENERAL_REPORT_SECTION_CONTRACT,
    )


def build_synthesis_with_primary_count(
    primary_count: int,
) -> ReportSynthesisContent:
    """Return deterministic exact-section synthesis with the requested primaries."""

    if not 0 <= primary_count <= 12:
        raise ValueError("primary_count must be between 0 and 12")
    remaining = primary_count
    sections: list[ReportSectionDraft] = []
    for section in load_synthesis().sections:
        claims: list[ClaimDraft] = []
        for claim in section.claims:
            importance = "primary" if remaining else "supporting"
            if remaining:
                remaining -= 1
            claims.append(claim.model_copy(update={"importance": importance}))
        sections.append(section.model_copy(update={"claims": tuple(claims)}))
    if remaining:
        raise ValueError("fixture does not contain enough claims")
    return ReportSynthesisContent(sections=tuple(sections))


def build_validated_contracts() -> tuple[
    ResearchObject,
    tuple[SourceRecord, ...],
    tuple[StructuredFact, ...],
    tuple[ReportClaim, ...],
    tuple[ReportSection, ...],
    tuple[ClaimEvidenceAuditRow, ...],
]:
    research_object, materials = load_normalized()
    facts = validate_fact_extraction(research_object, materials, load_extraction())
    claims, sections = validate_report_synthesis(
        research_object,
        facts,
        load_synthesis(),
    )
    source_records = tuple(material.source_record for material in materials)
    audit = build_claim_evidence_audit(
        research_object,
        source_records,
        facts,
        claims,
    )
    return research_object, source_records, facts, claims, sections, audit
