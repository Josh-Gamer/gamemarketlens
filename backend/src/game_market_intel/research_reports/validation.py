"""Fail-closed source/fact/claim relationship validation."""

from game_market_intel.research_reports.ids import (
    canonical_payload,
    claim_canonical_payload,
    create_claim_id,
    create_fact_id,
    fact_canonical_payload,
)
from game_market_intel.research_reports.models import (
    ClaimEvidenceAuditRow,
    FactExtractionContent,
    ReportClaim,
    ReportSection,
    ReportSectionDefinition,
    ReportSynthesisContent,
    ResearchObject,
    SourceRecord,
    StructuredFact,
    ValidatedSourceMaterial,
)

GENERAL_REPORT_SECTION_CONTRACT: tuple[ReportSectionDefinition, ...] = (
    ReportSectionDefinition(section_id="executive_summary", title="Executive summary"),
    ReportSectionDefinition(section_id="game_profile", title="Game profile"),
    ReportSectionDefinition(
        section_id="product_positioning",
        title="Product positioning",
    ),
    ReportSectionDefinition(
        section_id="core_experience_and_differentiation",
        title="Core experience and differentiation",
    ),
    ReportSectionDefinition(section_id="strengths", title="Strengths"),
    ReportSectionDefinition(
        section_id="weaknesses_and_player_pain_points",
        title="Weaknesses and player pain points",
    ),
    ReportSectionDefinition(
        section_id="player_feedback_themes",
        title="Player-feedback themes",
    ),
    ReportSectionDefinition(
        section_id="competitor_comparison",
        title="Competitor comparison",
    ),
    ReportSectionDefinition(
        section_id="recent_developments",
        title="Recent developments",
    ),
    ReportSectionDefinition(
        section_id="opportunities_and_risks",
        title="Opportunities and risks",
    ),
    ReportSectionDefinition(
        section_id="agent_summary_and_next_checks",
        title="Agent summary and next checks",
    ),
    ReportSectionDefinition(
        section_id="evidence_and_limitations",
        title="Evidence and limitations",
    ),
)


class ResearchCitationValidationError(ValueError):
    """A trusted publication relationship failed closed."""


def _require_research_object(
    research_object: ResearchObject,
    object_id: str,
    revision: int,
    label: str,
) -> None:
    if (
        object_id != research_object.research_object_id
        or revision != research_object.revision
    ):
        raise ResearchCitationValidationError(
            f"{label} belongs to a different research object or revision."
        )


def validate_fact_extraction(
    research_object: ResearchObject,
    sources: tuple[ValidatedSourceMaterial, ...],
    content: FactExtractionContent,
) -> tuple[StructuredFact, ...]:
    source_records = {
        material.source_record.source_id: material.source_record for material in sources
    }
    if len(source_records) != len(sources):
        raise ResearchCitationValidationError("Source IDs must be unique.")
    for record in source_records.values():
        _require_research_object(
            research_object,
            record.research_object_id,
            record.research_object_revision,
            "Source",
        )

    canonical_facts: set[str] = set()
    fact_ids: set[str] = set()
    facts: list[StructuredFact] = []
    for draft in content.facts:
        reference_ids = [reference.source_id for reference in draft.source_references]
        unknown = sorted(set(reference_ids) - set(source_records))
        if unknown:
            raise ResearchCitationValidationError(
                "Fact references an unknown source ID."
            )
        signature = canonical_payload(fact_canonical_payload(research_object, draft))
        if signature in canonical_facts:
            raise ResearchCitationValidationError(
                "Duplicate canonical facts are not allowed."
            )
        canonical_facts.add(signature)
        fact_id = create_fact_id(research_object, draft)
        if fact_id in fact_ids:
            raise ResearchCitationValidationError("Fact IDs must be unique.")
        fact_ids.add(fact_id)
        facts.append(
            StructuredFact(
                **draft.model_dump(),
                fact_id=fact_id,
                research_object_id=research_object.research_object_id,
                research_object_revision=research_object.revision,
            )
        )
    return tuple(facts)


def _validate_claim_classification(
    claim: ReportClaim,
    facts: tuple[StructuredFact, ...],
) -> None:
    classifications = {fact.classification for fact in facts}
    if (
        "analysis_inference" in classifications
        and claim.classification != "analysis_inference"
    ):
        raise ResearchCitationValidationError(
            "Claims supported by inference facts must remain analysis_inference."
        )
    if claim.classification == "observation" and classifications != {"observation"}:
        raise ResearchCitationValidationError(
            "Observation claims require observation-only fact support."
        )
    if (
        claim.classification == "quotation_summary"
        and "analysis_inference" in classifications
    ):
        raise ResearchCitationValidationError(
            "Quotation-summary claims cannot use inference as their factual basis."
        )


def validate_report_synthesis(
    research_object: ResearchObject,
    facts: tuple[StructuredFact, ...],
    content: ReportSynthesisContent,
    section_contract: tuple[ReportSectionDefinition, ...] = (
        GENERAL_REPORT_SECTION_CONTRACT
    ),
) -> tuple[tuple[ReportClaim, ...], tuple[ReportSection, ...]]:
    expected_ids = tuple(definition.section_id for definition in section_contract)
    actual_ids = tuple(section.section_id for section in content.sections)
    if expected_ids != actual_ids:
        raise ResearchCitationValidationError(
            "Report sections must match the exact fixed section order."
        )

    facts_by_id = {fact.fact_id: fact for fact in facts}
    if len(facts_by_id) != len(facts):
        raise ResearchCitationValidationError("Fact IDs must be unique.")
    for fact in facts:
        _require_research_object(
            research_object,
            fact.research_object_id,
            fact.research_object_revision,
            "Fact",
        )

    claim_count = sum(len(section.claims) for section in content.sections)
    if not 1 <= claim_count <= 48:
        raise ResearchCitationValidationError(
            "A report must contain between 1 and 48 claims."
        )
    primary_count = sum(
        claim.importance == "primary"
        for section in content.sections
        for claim in section.claims
    )
    if not 1 <= primary_count <= 5:
        raise ResearchCitationValidationError(
            "A report must contain between 1 and 5 primary claims; "
            f"received {primary_count}."
        )

    canonical_claims: set[str] = set()
    claim_ids: set[str] = set()
    claims: list[ReportClaim] = []
    sections: list[ReportSection] = []
    for definition, section in zip(section_contract, content.sections, strict=True):
        section_claim_ids: list[str] = []
        for draft in section.claims:
            unknown = sorted(set(draft.fact_ids) - set(facts_by_id))
            if unknown:
                raise ResearchCitationValidationError(
                    "Claim references an unknown fact ID."
                )
            supporting_facts = tuple(facts_by_id[fact_id] for fact_id in draft.fact_ids)
            signature = canonical_payload(
                claim_canonical_payload(
                    research_object,
                    section.section_id,
                    draft,
                )
            )
            if signature in canonical_claims:
                raise ResearchCitationValidationError(
                    "Duplicate canonical claims are not allowed."
                )
            canonical_claims.add(signature)
            claim_id = create_claim_id(research_object, section.section_id, draft)
            if claim_id in claim_ids:
                raise ResearchCitationValidationError("Claim IDs must be unique.")
            claim_ids.add(claim_id)
            claim = ReportClaim(
                **draft.model_dump(),
                claim_id=claim_id,
                research_object_id=research_object.research_object_id,
                research_object_revision=research_object.revision,
                section_id=section.section_id,
            )
            _validate_claim_classification(claim, supporting_facts)
            claims.append(claim)
            section_claim_ids.append(claim_id)
        sections.append(
            ReportSection(
                section_id=section.section_id,
                title=definition.title,
                status=section.status,
                summary=section.summary,
                limitation=section.limitation,
                claim_ids=tuple(section_claim_ids),
            )
        )
    return tuple(claims), tuple(sections)


def derive_top_finding_claim_ids(claims: tuple[ReportClaim, ...]) -> tuple[str, ...]:
    top_findings = tuple(
        claim.claim_id for claim in claims if claim.importance == "primary"
    )
    if not 1 <= len(top_findings) <= 5 or len(set(top_findings)) != len(top_findings):
        raise ResearchCitationValidationError(
            "Top findings must contain 1-5 unique primary claim IDs."
        )
    return top_findings


def build_claim_evidence_audit(
    research_object: ResearchObject,
    sources: tuple[SourceRecord, ...],
    facts: tuple[StructuredFact, ...],
    claims: tuple[ReportClaim, ...],
) -> tuple[ClaimEvidenceAuditRow, ...]:
    facts_by_id = {fact.fact_id: fact for fact in facts}
    source_ids = {source.source_id for source in sources}
    rows: list[ClaimEvidenceAuditRow] = []
    for claim in claims:
        resolved_sources: list[str] = []
        for fact_id in claim.fact_ids:
            fact = facts_by_id.get(fact_id)
            if fact is None:
                raise ResearchCitationValidationError(
                    "Citation audit found a dangling fact reference."
                )
            for reference in fact.source_references:
                if reference.source_id not in source_ids:
                    raise ResearchCitationValidationError(
                        "Citation audit found a dangling source reference."
                    )
                if reference.source_id not in resolved_sources:
                    resolved_sources.append(reference.source_id)
        rows.append(
            ClaimEvidenceAuditRow(
                claim_id=claim.claim_id,
                section_id=claim.section_id,
                resolved_fact_ids=claim.fact_ids,
                resolved_source_ids=tuple(resolved_sources),
            )
        )
    audit = tuple(rows)
    validate_claim_evidence_audit(research_object, sources, facts, claims, audit)
    return audit


def validate_claim_evidence_audit(
    research_object: ResearchObject,
    sources: tuple[SourceRecord, ...],
    facts: tuple[StructuredFact, ...],
    claims: tuple[ReportClaim, ...],
    audit: tuple[ClaimEvidenceAuditRow, ...],
) -> None:
    source_by_id = {source.source_id: source for source in sources}
    fact_by_id = {fact.fact_id: fact for fact in facts}
    claim_by_id = {claim.claim_id: claim for claim in claims}
    if len(source_by_id) != len(sources):
        raise ResearchCitationValidationError("Source IDs must be unique.")
    if len(fact_by_id) != len(facts):
        raise ResearchCitationValidationError("Fact IDs must be unique.")
    if len(claim_by_id) != len(claims):
        raise ResearchCitationValidationError("Claim IDs must be unique.")
    row_ids = [row.claim_id for row in audit]
    if len(row_ids) != len(set(row_ids)):
        raise ResearchCitationValidationError("Audit claim rows must be unique.")
    if set(row_ids) != set(claim_by_id):
        raise ResearchCitationValidationError(
            "Every claim must have exactly one citation-audit row."
        )

    for source in sources:
        _require_research_object(
            research_object,
            source.research_object_id,
            source.research_object_revision,
            "Source",
        )
    for fact in facts:
        _require_research_object(
            research_object,
            fact.research_object_id,
            fact.research_object_revision,
            "Fact",
        )
    for claim in claims:
        _require_research_object(
            research_object,
            claim.research_object_id,
            claim.research_object_revision,
            "Claim",
        )

    for row in audit:
        claim = claim_by_id[row.claim_id]
        if row.section_id != claim.section_id:
            raise ResearchCitationValidationError(
                "Audit section does not match its claim."
            )
        if row.resolved_fact_ids != claim.fact_ids:
            raise ResearchCitationValidationError(
                "Audit fact expansion does not match its claim."
            )
        expected_sources: list[str] = []
        for fact_id in claim.fact_ids:
            resolved_fact = fact_by_id.get(fact_id)
            if resolved_fact is None:
                raise ResearchCitationValidationError(
                    "Audit contains a dangling fact reference."
                )
            if not resolved_fact.source_references:
                raise ResearchCitationValidationError(
                    "Every supporting fact must resolve to a source."
                )
            for reference in resolved_fact.source_references:
                if reference.source_id not in source_by_id:
                    raise ResearchCitationValidationError(
                        "Audit contains a dangling source reference."
                    )
                if reference.source_id not in expected_sources:
                    expected_sources.append(reference.source_id)
        if row.resolved_source_ids != tuple(expected_sources):
            raise ResearchCitationValidationError(
                "Audit source expansion does not match its facts."
            )
