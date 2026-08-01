"""Shared checked-in inputs for automatic-report contract tests."""

from pathlib import Path

from game_market_intel.research_reports.models import (
    ClaimEvidenceAuditRow,
    FactExtractionContent,
    ReportClaim,
    ReportSection,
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
from game_market_intel.research_reports.validation import (
    build_claim_evidence_audit,
    validate_fact_extraction,
    validate_report_synthesis,
)

ROOT = Path(__file__).resolve().parents[2]
EXAMPLE_ROOT = ROOT / "data" / "research_reports" / "examples" / "synthetic_foundation"
SOURCE_PACKET_PATH = EXAMPLE_ROOT / "source_packet.json"
FACT_FIXTURE_PATH = EXAMPLE_ROOT / "fixture_fact_extraction.json"
SYNTHESIS_FIXTURE_PATH = EXAMPLE_ROOT / "fixture_report_synthesis.json"


def load_packet() -> ResearchSourcePacket:
    return load_research_source_packet(SOURCE_PACKET_PATH)


def load_normalized() -> tuple[ResearchObject, tuple[ValidatedSourceMaterial, ...]]:
    return normalize_research_packet(load_packet())


def load_extraction() -> FactExtractionContent:
    return FactExtractionContent.model_validate_json(
        FACT_FIXTURE_PATH.read_text(encoding="utf-8")
    )


def load_synthesis() -> ReportSynthesisContent:
    return ReportSynthesisContent.model_validate_json(
        SYNTHESIS_FIXTURE_PATH.read_text(encoding="utf-8")
    )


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
