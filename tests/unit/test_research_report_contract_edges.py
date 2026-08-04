"""Additional fail-closed coverage for the approved G1 contract edges."""

import json
from copy import deepcopy
from typing import Any

import pytest
from pydantic import ValidationError
from research_report_test_support import (
    SOURCE_PACKET_PATH,
    build_synthesis_with_primary_count,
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
    build_claim_evidence_audit,
    derive_top_finding_claim_ids,
    validate_claim_evidence_audit,
    validate_fact_extraction,
    validate_report_synthesis,
)


def _packet_payload() -> dict[str, Any]:
    payload = json.loads(SOURCE_PACKET_PATH.read_text(encoding="utf-8"))
    assert isinstance(payload, dict)
    return payload


def _synthesis_payload() -> dict[str, Any]:
    return load_synthesis().model_dump(mode="json")


@pytest.mark.parametrize(
    "mutation",
    [
        "missing_canonical_url",
        "zero_sources",
        "thirteen_sources",
        "empty_content",
        "source_over_cap",
        "zero_limitations",
        "too_many_limitations",
    ],
)
def test_packet_required_fields_and_count_bounds_fail_closed(mutation: str) -> None:
    payload = _packet_payload()
    if mutation == "missing_canonical_url":
        payload["research_object"].pop("canonical_url")
    elif mutation == "zero_sources":
        payload["sources"] = []
    elif mutation == "thirteen_sources":
        copies = []
        for index in range(13):
            source = deepcopy(payload["sources"][0])
            source["source_key"] = f"bounded-source-{index}"
            source["canonical_url"] = f"https://example.com/bounded-source-{index}"
            source["provider_source_id"] = f"bounded-provider-{index}"
            copies.append(source)
        payload["sources"] = copies
    elif mutation == "empty_content":
        payload["sources"][0]["content_text"] = ""
    elif mutation == "source_over_cap":
        payload["sources"][0]["content_text"] = "x" * 8001
    elif mutation == "zero_limitations":
        payload["packet_limitations"] = []
    elif mutation == "too_many_limitations":
        payload["packet_limitations"] = ["bounded"] * 21

    with pytest.raises(ValidationError):
        ResearchSourcePacket.model_validate(payload)


def test_research_object_id_changes_with_canonical_content() -> None:
    payload = _packet_payload()
    original = ResearchSourcePacket.model_validate(payload)
    changed_payload = deepcopy(payload)
    changed_payload["research_object"]["canonical_source_id"] += "-changed"
    changed = ResearchSourcePacket.model_validate(changed_payload)

    original_object, _ = normalize_research_packet(original)
    changed_object, _ = normalize_research_packet(changed)

    assert original_object.research_object_id != changed_object.research_object_id


@pytest.mark.parametrize(
    "mutation",
    ["empty_references", "duplicate_reference", "nine_references", "trusted_id"],
)
def test_fact_draft_reference_and_trusted_id_contracts(mutation: str) -> None:
    payload = load_extraction().facts[0].model_dump(mode="json")
    if mutation == "empty_references":
        payload["source_references"] = []
    elif mutation == "duplicate_reference":
        payload["source_references"].append(deepcopy(payload["source_references"][0]))
    elif mutation == "nine_references":
        source_id = payload["source_references"][0]["source_id"]
        payload["source_references"] = [
            {"source_id": source_id, "locator": f"bounded locator {index}"}
            for index in range(9)
        ]
    elif mutation == "trusted_id":
        payload["fact_id"] = "fact-000000000000"

    with pytest.raises(ValidationError):
        FactDraft.model_validate(payload)


def test_fact_count_conflict_classification_and_content_owned_ids() -> None:
    research_object, materials = load_normalized()
    extraction = load_extraction()
    facts = validate_fact_extraction(research_object, materials, extraction)

    with pytest.raises(ValidationError):
        FactExtractionContent(facts=tuple(extraction.facts[0] for _ in range(65)))

    changed_payload = extraction.model_dump(mode="json")
    changed_payload["facts"][0]["statement"] += " Material change."
    changed_facts = validate_fact_extraction(
        research_object,
        materials,
        FactExtractionContent.model_validate(changed_payload),
    )

    assert facts[0].fact_id != changed_facts[0].fact_id
    assert any(fact.conflict_group for fact in facts)
    assert {fact.classification for fact in facts} == {
        "observation",
        "quotation_summary",
        "analysis_inference",
    }


def test_fact_validation_rejects_cross_object_sources() -> None:
    research_object, materials = load_normalized()
    record_payload = materials[0].source_record.model_dump(mode="json")
    record_payload["research_object_id"] = "game-000000000000"
    wrong_record = SourceRecord.model_validate(record_payload)
    wrong_material = type(materials[0])(
        source_record=wrong_record,
        content_text=materials[0].content_text,
    )

    with pytest.raises(ResearchCitationValidationError, match="different research"):
        validate_fact_extraction(
            research_object,
            (wrong_material, *materials[1:]),
            load_extraction(),
        )


def test_section_set_missing_duplicate_unknown_and_reordered_fail_closed() -> None:
    research_object, _, facts, _, _, _ = build_validated_contracts()
    synthesis = load_synthesis()

    with pytest.raises(ValidationError):
        ReportSynthesisContent(sections=synthesis.sections[:-1])

    duplicate = ReportSynthesisContent(
        sections=(synthesis.sections[0], synthesis.sections[0], *synthesis.sections[2:])
    )
    with pytest.raises(ResearchCitationValidationError, match="exact fixed"):
        validate_report_synthesis(research_object, facts, duplicate)

    unknown_payload = _synthesis_payload()
    unknown_payload["sections"][0]["section_id"] = "unknown_section"
    with pytest.raises(ValidationError):
        ReportSynthesisContent.model_validate(unknown_payload)

    reordered = ReportSynthesisContent(
        sections=(synthesis.sections[1], synthesis.sections[0], *synthesis.sections[2:])
    )
    with pytest.raises(ResearchCitationValidationError, match="exact fixed"):
        validate_report_synthesis(research_object, facts, reordered)


def test_section_and_claim_draft_contract_edges_fail_closed() -> None:
    synthesis = load_synthesis()
    available = synthesis.sections[0].model_dump(mode="json")

    missing_summary = deepcopy(available)
    missing_summary["summary"] = None
    with pytest.raises(ValidationError):
        ReportSectionDraft.model_validate(missing_summary)

    missing_claims = deepcopy(available)
    missing_claims["claims"] = []
    with pytest.raises(ValidationError):
        ReportSectionDraft.model_validate(missing_claims)

    missing_limitation: dict[str, object] = {
        "section_id": "executive_summary",
        "status": "not_collected",
        "summary": None,
        "limitation": None,
        "claims": [],
    }
    with pytest.raises(ValidationError):
        ReportSectionDraft.model_validate(missing_limitation)

    duplicate_refs = deepcopy(available)
    duplicate_refs["claims"][0]["fact_ids"].append(
        duplicate_refs["claims"][0]["fact_ids"][0]
    )
    with pytest.raises(ValidationError):
        ReportSectionDraft.model_validate(duplicate_refs)

    provider_owned_id = deepcopy(available)
    provider_owned_id["claims"][0]["claim_id"] = "claim-000000000000"
    with pytest.raises(ValidationError):
        ReportSectionDraft.model_validate(provider_owned_id)


@pytest.mark.parametrize("primary_count", [0, 6])
def test_report_primary_count_invalid_boundaries_fail_closed(
    primary_count: int,
) -> None:
    research_object, materials = load_normalized()
    facts = validate_fact_extraction(research_object, materials, load_extraction())
    synthesis = build_synthesis_with_primary_count(primary_count)
    total_claims = sum(len(section.claims) for section in synthesis.sections)

    assert total_claims == 16
    assert 1 <= total_claims <= 48
    assert (
        sum(
            claim.importance == "primary"
            for section in synthesis.sections
            for claim in section.claims
        )
        == primary_count
    )
    with pytest.raises(ResearchCitationValidationError) as error:
        validate_report_synthesis(research_object, facts, synthesis)
    assert str(error.value) == (
        "A report must contain between 1 and 5 primary claims; "
        f"received {primary_count}."
    )


@pytest.mark.parametrize("primary_count", [1, 5])
def test_report_primary_count_valid_boundaries_publish_resolved_citations(
    primary_count: int,
) -> None:
    research_object, materials = load_normalized()
    sources = tuple(material.source_record for material in materials)
    facts = validate_fact_extraction(research_object, materials, load_extraction())
    claims, sections = validate_report_synthesis(
        research_object,
        facts,
        build_synthesis_with_primary_count(primary_count),
    )
    top_findings = derive_top_finding_claim_ids(claims)
    audit = build_claim_evidence_audit(research_object, sources, facts, claims)

    assert len(sections) == 12
    assert len(top_findings) == primary_count
    assert len(set(top_findings)) == primary_count
    assert top_findings == tuple(
        claim.claim_id for claim in claims if claim.importance == "primary"
    )
    assert any(claim.importance == "supporting" for claim in claims)
    assert tuple(row.claim_id for row in audit) == tuple(
        claim.claim_id for claim in claims
    )
    assert all(row.resolved_fact_ids for row in audit)
    assert all(row.resolved_source_ids for row in audit)


def test_claim_id_changes_with_normalized_claim_content() -> None:
    research_object, _, facts, claims, _, _ = build_validated_contracts()
    payload = _synthesis_payload()
    payload["sections"][0]["claims"][0]["statement"] += " Material change."
    changed_claims, _ = validate_report_synthesis(
        research_object,
        facts,
        ReportSynthesisContent.model_validate(payload),
    )

    assert claims[0].claim_id != changed_claims[0].claim_id


def test_audit_duplicate_cross_object_and_dangling_edges_fail_closed() -> None:
    research_object, sources, facts, claims, _, audit = build_validated_contracts()

    with pytest.raises(ResearchCitationValidationError, match="rows must be unique"):
        validate_claim_evidence_audit(
            research_object,
            sources,
            facts,
            claims,
            (audit[0], audit[0], *audit[1:]),
        )

    fact_payload = facts[0].model_dump(mode="json")
    fact_payload["research_object_id"] = "game-000000000000"
    cross_fact = type(facts[0]).model_validate(fact_payload)
    with pytest.raises(ResearchCitationValidationError, match="different research"):
        validate_claim_evidence_audit(
            research_object,
            sources,
            (cross_fact, *facts[1:]),
            claims,
            audit,
        )

    claim_payload = claims[0].model_dump(mode="json")
    claim_payload["research_object_id"] = "game-000000000000"
    cross_claim = type(claims[0]).model_validate(claim_payload)
    with pytest.raises(ResearchCitationValidationError, match="different research"):
        validate_claim_evidence_audit(
            research_object,
            sources,
            facts,
            (cross_claim, *claims[1:]),
            audit,
        )

    dangling_claim_payload = claims[0].model_dump(mode="json")
    dangling_claim_payload["fact_ids"] = ["fact-000000000000"]
    dangling_claim = type(claims[0]).model_validate(dangling_claim_payload)
    dangling_row_payload = audit[0].model_dump(mode="json")
    dangling_row_payload["resolved_fact_ids"] = ["fact-000000000000"]
    dangling_row = ClaimEvidenceAuditRow.model_validate(dangling_row_payload)
    with pytest.raises(ResearchCitationValidationError, match="dangling fact"):
        validate_claim_evidence_audit(
            research_object,
            sources,
            facts,
            (dangling_claim, *claims[1:]),
            (dangling_row, *audit[1:]),
        )

    target_fact_id = claims[0].fact_ids[0]
    target_fact = next(fact for fact in facts if fact.fact_id == target_fact_id)
    dangling_fact_payload = target_fact.model_dump(mode="json")
    dangling_fact_payload["source_references"][0]["source_id"] = "src-000000000000"
    dangling_source_fact = type(target_fact).model_validate(dangling_fact_payload)
    facts_with_dangling_source = tuple(
        dangling_source_fact if fact.fact_id == target_fact_id else fact
        for fact in facts
    )
    with pytest.raises(ResearchCitationValidationError, match="dangling source"):
        validate_claim_evidence_audit(
            research_object,
            sources,
            facts_with_dangling_source,
            claims,
            audit,
        )


def test_all_trusted_identifier_prefix_models_reject_invalid_values() -> None:
    research_object, _, facts, claims, _, _ = build_validated_contracts()

    object_payload = research_object.model_dump(mode="json")
    object_payload["research_object_id"] = "game-invalid"
    with pytest.raises(ValidationError):
        type(research_object).model_validate(object_payload)

    fact_payload = facts[0].model_dump(mode="json")
    fact_payload["fact_id"] = "fact-invalid"
    with pytest.raises(ValidationError):
        type(facts[0]).model_validate(fact_payload)

    claim_payload = claims[0].model_dump(mode="json")
    claim_payload["claim_id"] = "claim-invalid"
    with pytest.raises(ValidationError):
        type(claims[0]).model_validate(claim_payload)
