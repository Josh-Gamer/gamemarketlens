"""Strict contract and relationship tests for automatic research reports."""

import json
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from pydantic import ValidationError
from research_report_test_support import (
    SOURCE_PACKET_PATH,
    build_validated_contracts,
    load_extraction,
    load_normalized,
    load_synthesis,
)

from game_market_intel.research_reports.models import (
    ClaimEvidenceAuditRow,
    FactDraft,
    FactExtractionContent,
    ReportSectionDraft,
    ReportSynthesisContent,
    ResearchSourcePacket,
    SourceRecord,
)
from game_market_intel.research_reports.packets import normalize_research_packet
from game_market_intel.research_reports.validation import (
    ResearchCitationValidationError,
    derive_top_finding_claim_ids,
    validate_claim_evidence_audit,
    validate_fact_extraction,
    validate_report_synthesis,
)


def _packet_payload() -> dict[str, Any]:
    value = json.loads(SOURCE_PACKET_PATH.read_text(encoding="utf-8"))
    assert isinstance(value, dict)
    return value


def _synthesis_payload() -> dict[str, Any]:
    return load_synthesis().model_dump(mode="json")


def test_packet_normalization_owns_deterministic_ids_and_hides_raw_content() -> None:
    first_object, first_materials = load_normalized()
    second_object, second_materials = load_normalized()

    assert first_object.research_object_id == "game-af56894bf361"
    assert first_object == second_object
    assert [item.source_record.source_id for item in first_materials] == [
        item.source_record.source_id for item in second_materials
    ]
    assert len(first_materials) == 6
    assert "content_text" not in SourceRecord.model_fields
    assert "RAW_SOURCE_BODY_ONLY_G1_MARKER" in first_materials[1].content_text
    assert (
        "RAW_SOURCE_BODY_ONLY_G1_MARKER"
        not in first_materials[1].source_record.safe_excerpt
    )


def test_source_id_changes_when_source_content_changes() -> None:
    payload = _packet_payload()
    original_packet = ResearchSourcePacket.model_validate(payload)
    changed_payload = deepcopy(payload)
    changed_payload["sources"][0]["content_text"] += " Material change."
    changed_packet = ResearchSourcePacket.model_validate(changed_payload)

    _, original_materials = normalize_research_packet(original_packet)
    _, changed_materials = normalize_research_packet(changed_packet)

    assert original_materials[0].source_record.source_id != (
        changed_materials[0].source_record.source_id
    )


@pytest.mark.parametrize(
    "mutation",
    [
        "extra_field",
        "duplicate_source_key",
        "duplicate_canonical_source",
        "naive_retrieved_at",
        "future_published_at",
        "oversized_packet",
    ],
)
def test_packet_contract_rejects_invalid_shapes_and_bounds(mutation: str) -> None:
    payload = _packet_payload()
    sources = payload["sources"]
    if mutation == "extra_field":
        payload["unexpected"] = True
    elif mutation == "duplicate_source_key":
        sources[1]["source_key"] = sources[0]["source_key"]
    elif mutation == "duplicate_canonical_source":
        sources[1]["canonical_url"] = sources[0]["canonical_url"]
        sources[1]["provider_source_id"] = sources[0]["provider_source_id"]
    elif mutation == "naive_retrieved_at":
        sources[0]["retrieved_at"] = "2026-07-01T00:00:00"
    elif mutation == "future_published_at":
        sources[0]["published_at"] = "2026-08-02T00:00:00Z"
    elif mutation == "oversized_packet":
        for source in sources:
            source["content_text"] = "x" * 8000
        sources[0]["content_text"] += "y"

    with pytest.raises(ValidationError):
        ResearchSourcePacket.model_validate(payload)


def test_fact_validation_rejects_unknown_and_duplicate_references() -> None:
    research_object, materials = load_normalized()
    extraction = load_extraction()
    first_payload = extraction.facts[0].model_dump(mode="json")
    first_payload["source_references"][0]["source_id"] = "src-000000000000"
    unknown_fact = FactDraft.model_validate(first_payload)

    with pytest.raises(ResearchCitationValidationError, match="unknown source"):
        validate_fact_extraction(
            research_object,
            materials,
            FactExtractionContent(facts=(unknown_fact,)),
        )

    with pytest.raises(ResearchCitationValidationError, match="Duplicate canonical"):
        validate_fact_extraction(
            research_object,
            materials,
            FactExtractionContent(facts=(extraction.facts[0], extraction.facts[0])),
        )


def test_fact_and_claim_ids_are_stable_for_validated_fixtures() -> None:
    research_object, materials = load_normalized()
    first = validate_fact_extraction(research_object, materials, load_extraction())
    second = validate_fact_extraction(research_object, materials, load_extraction())
    first_claims, _ = validate_report_synthesis(
        research_object,
        first,
        load_synthesis(),
    )
    second_claims, _ = validate_report_synthesis(
        research_object,
        second,
        load_synthesis(),
    )

    assert [fact.fact_id for fact in first] == [fact.fact_id for fact in second]
    assert [claim.claim_id for claim in first_claims] == [
        claim.claim_id for claim in second_claims
    ]
    assert len({fact.fact_id for fact in first}) == len(first)
    assert len({claim.claim_id for claim in first_claims}) == len(first_claims)


def test_synthesis_requires_exact_section_order_and_known_fact_ids() -> None:
    research_object, _, facts, _, _, _ = build_validated_contracts()
    synthesis = load_synthesis()
    reordered = ReportSynthesisContent(
        sections=(synthesis.sections[1], synthesis.sections[0], *synthesis.sections[2:])
    )

    with pytest.raises(ResearchCitationValidationError, match="exact fixed"):
        validate_report_synthesis(research_object, facts, reordered)

    payload = _synthesis_payload()
    payload["sections"][0]["claims"][0]["fact_ids"] = ["fact-000000000000"]
    unknown_fact = ReportSynthesisContent.model_validate(payload)
    with pytest.raises(ResearchCitationValidationError, match="unknown fact"):
        validate_report_synthesis(research_object, facts, unknown_fact)


def test_section_status_contract_rejects_claims_in_unavailable_sections() -> None:
    synthesis = load_synthesis()
    claim = synthesis.sections[0].claims[0]

    for status in (
        "insufficient_evidence",
        "not_collected",
        "source_unavailable",
        "conflicting_sources",
    ):
        section = ReportSectionDraft.model_validate(
            {
                "section_id": "executive_summary",
                "status": status,
                "summary": None,
                "limitation": "Bounded unavailable state.",
                "claims": [],
            }
        )
        assert section.status == status
        with pytest.raises(ValidationError):
            ReportSectionDraft.model_validate(
                {
                    **section.model_dump(mode="json"),
                    "claims": [claim.model_dump(mode="json")],
                }
            )


def test_claim_classification_cannot_escalate_inference_to_observation() -> None:
    research_object, _, facts, _, _, _ = build_validated_contracts()
    payload = _synthesis_payload()
    inference_claim = next(
        claim
        for section in payload["sections"]
        for claim in section["claims"]
        if claim["classification"] == "analysis_inference"
    )
    inference_claim["classification"] = "observation"
    synthesis = ReportSynthesisContent.model_validate(payload)

    with pytest.raises(ResearchCitationValidationError, match="inference"):
        validate_report_synthesis(research_object, facts, synthesis)


def test_primary_claim_bounds_and_top_finding_order_fail_closed() -> None:
    research_object, _, facts, _, _, _ = build_validated_contracts()
    no_primary_payload = _synthesis_payload()
    for section in no_primary_payload["sections"]:
        for claim in section["claims"]:
            claim["importance"] = "supporting"
    with pytest.raises(ResearchCitationValidationError, match="1 and 5 primary"):
        validate_report_synthesis(
            research_object,
            facts,
            ReportSynthesisContent.model_validate(no_primary_payload),
        )

    too_many_payload = _synthesis_payload()
    promoted = 0
    for section in too_many_payload["sections"]:
        for claim in section["claims"]:
            claim["importance"] = "primary"
            promoted += 1
            if promoted == 6:
                break
        if promoted == 6:
            break
    with pytest.raises(ResearchCitationValidationError, match="1 and 5 primary"):
        validate_report_synthesis(
            research_object,
            facts,
            ReportSynthesisContent.model_validate(too_many_payload),
        )

    _, _, _, claims, _, _ = build_validated_contracts()
    top_ids = derive_top_finding_claim_ids(claims)
    assert top_ids == tuple(
        claim.claim_id for claim in claims if claim.importance == "primary"
    )


def test_audit_rejects_missing_rows_wrong_expansion_and_cross_revision() -> None:
    research_object, sources, facts, claims, _, audit = build_validated_contracts()

    with pytest.raises(ResearchCitationValidationError, match="exactly one"):
        validate_claim_evidence_audit(
            research_object,
            sources,
            facts,
            claims,
            audit[1:],
        )

    wrong_row = ClaimEvidenceAuditRow(
        claim_id=audit[0].claim_id,
        section_id=audit[0].section_id,
        resolved_fact_ids=audit[0].resolved_fact_ids,
        resolved_source_ids=(sources[-1].source_id,),
    )
    with pytest.raises(ResearchCitationValidationError, match="source expansion"):
        validate_claim_evidence_audit(
            research_object,
            sources,
            facts,
            claims,
            (wrong_row, *audit[1:]),
        )

    source_payload = sources[0].model_dump(mode="json")
    source_payload["research_object_revision"] = research_object.revision + 1
    wrong_revision = SourceRecord.model_validate(source_payload)
    with pytest.raises(ResearchCitationValidationError, match="different research"):
        validate_claim_evidence_audit(
            research_object,
            (wrong_revision, *sources[1:]),
            facts,
            claims,
            audit,
        )


def test_identifier_and_timestamp_patterns_are_strict() -> None:
    _, sources, _, _, _, audit = build_validated_contracts()
    source_payload = sources[0].model_dump(mode="json")
    source_payload["source_id"] = "src-NOT-VALID"
    with pytest.raises(ValidationError):
        SourceRecord.model_validate(source_payload)

    row_payload = audit[0].model_dump(mode="json")
    row_payload["claim_id"] = "claim-short"
    with pytest.raises(ValidationError):
        ClaimEvidenceAuditRow.model_validate(row_payload)

    payload = _packet_payload()
    retrieved = datetime.now(UTC)
    payload["sources"][0]["retrieved_at"] = retrieved.isoformat()
    payload["sources"][0]["published_at"] = (
        retrieved + timedelta(seconds=1)
    ).isoformat()
    with pytest.raises(ValidationError):
        ResearchSourcePacket.model_validate(payload)
