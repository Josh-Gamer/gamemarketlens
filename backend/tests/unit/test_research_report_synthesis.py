"""Deterministic fact-allocation and primary-selection contract tests."""

import json
from collections.abc import Callable
from dataclasses import replace

import pytest
from pydantic import ValidationError
from research_report_test_support import (
    load_extraction,
    load_normalized,
    load_selection,
)

from game_market_intel.llm.base import ProviderExecutionError
from game_market_intel.research_report_examples import get_research_report_example
from game_market_intel.research_reports.models import (
    FactType,
    ReportSectionDraft,
    ReportSynthesisContent,
    ResearchObject,
    SourceRecord,
    StructuredFact,
)
from game_market_intel.research_reports.synthesis import (
    CONTENT_SECTION_IDS,
    FACT_TYPE_SECTION_MATRIX,
    ContentSectionId,
    ReportCoveragePlan,
    ReportFactSelectionPlan,
    ReportProjectionInventory,
    SectionCoverageOutcome,
    build_report_projection_inventory,
    collected_report_coverage,
    project_report_fact_selection,
    selected_igdb_profile_coverage,
)
from game_market_intel.research_reports.validation import (
    GENERAL_REPORT_SECTION_CONTRACT,
    validate_fact_extraction,
)

INVALID_PLAN = (
    "The report-synthesis plan did not satisfy the required structured contract."
)


def _contracts() -> tuple[
    ResearchObject, tuple[SourceRecord, ...], tuple[StructuredFact, ...]
]:
    research_object, materials = load_normalized()
    sources = tuple(material.source_record for material in materials)
    facts = validate_fact_extraction(research_object, materials, load_extraction())
    return research_object, sources, facts


def _inventory(
    *,
    facts: tuple[StructuredFact, ...] | None = None,
    coverage: ReportCoveragePlan | None = None,
) -> ReportProjectionInventory:
    research_object, sources, default_facts = _contracts()
    return build_report_projection_inventory(
        research_object,
        sources,
        default_facts if facts is None else facts,
        collected_report_coverage() if coverage is None else coverage,
        GENERAL_REPORT_SECTION_CONTRACT,
    )


def _project(
    selection: ReportFactSelectionPlan | None = None,
    *,
    facts: tuple[StructuredFact, ...] | None = None,
    coverage: ReportCoveragePlan | None = None,
) -> ReportSynthesisContent:
    return project_report_fact_selection(
        _inventory(facts=facts, coverage=coverage),
        load_selection() if selection is None else selection,
        GENERAL_REPORT_SECTION_CONTRACT,
    )


def _section(
    synthesis: ReportSynthesisContent,
    section_id: str,
) -> ReportSectionDraft:
    return next(
        section for section in synthesis.sections if section.section_id == section_id
    )


def _replace_coverage(
    coverage: ReportCoveragePlan,
    section_id: ContentSectionId,
    outcome: SectionCoverageOutcome,
) -> ReportCoveragePlan:
    return coverage.model_copy(
        update={
            "sections": tuple(
                item.model_copy(update={"outcome": outcome})
                if item.section_id == section_id
                else item
                for item in coverage.sections
            )
        }
    )


def _assert_invalid(call: Callable[[], object]) -> None:
    with pytest.raises(ProviderExecutionError) as error:
        call()
    assert str(error.value) == INVALID_PLAN


def _seed_facts(count: int) -> tuple[StructuredFact, ...]:
    _, _, facts = _contracts()
    seed = facts[0]
    return tuple(
        seed.model_copy(update={"fact_id": f"fact-{index:012x}"})
        for index in range(count)
    )


def test_provider_output_schema_is_one_strict_primary_membership_property() -> None:
    schema = ReportFactSelectionPlan.model_json_schema()
    selector = schema["properties"]["primary_fact_ids"]
    serialized = json.dumps(schema, sort_keys=True)

    assert schema["type"] == "object"
    assert schema["additionalProperties"] is False
    assert set(schema["properties"]) == {"primary_fact_ids"}
    assert schema["required"] == ["primary_fact_ids"]
    assert selector["minItems"] == 1
    assert selector["maxItems"] == 5
    assert selector["items"]["pattern"] == r"^fact-[0-9a-f]{12}$"
    for forbidden in (
        "section_plans",
        "section_id",
        "status",
        "claims",
        "claim_key",
        "statement",
        "classification",
        "importance",
        "summary",
        "limitation",
        "reasoning",
        "uniqueItems",
        "anyOf",
        "oneOf",
        "discriminator",
    ):
        assert forbidden not in serialized

    payload = load_selection().model_dump(mode="python")
    for extra in ("section_plans", "claim_key"):
        with pytest.raises(ValidationError):
            ReportFactSelectionPlan.model_validate({**payload, extra: []})


@pytest.mark.parametrize(
    ("count", "accepted"), [(0, False), (1, True), (5, True), (6, False)]
)
def test_primary_selection_schema_enforces_one_to_five(
    count: int,
    accepted: bool,
) -> None:
    ids = tuple(f"fact-{index:012x}" for index in range(count))
    if accepted:
        assert (
            len(ReportFactSelectionPlan(primary_fact_ids=ids).primary_fact_ids) == count
        )
    else:
        with pytest.raises(ValidationError):
            ReportFactSelectionPlan(primary_fact_ids=ids)

    with pytest.raises(ValidationError):
        ReportFactSelectionPlan(primary_fact_ids=(" fact-000000000001",))


def test_inventory_and_projector_publish_every_lawful_fact_once() -> None:
    _, _, facts = _contracts()
    inventory = _inventory()
    selection = load_selection()
    synthesis = _project(selection)
    titles = {
        definition.section_id: definition.title
        for definition in GENERAL_REPORT_SECTION_CONTRACT
    }
    expected_publishable = tuple(
        fact
        for section_id in CONTENT_SECTION_IDS
        for fact in facts
        if FACT_TYPE_SECTION_MATRIX[fact.fact_type] == section_id
        and fact.conflict_group is None
        and (
            fact.classification != "analysis_inference"
            or len({reference.source_id for reference in fact.source_references}) >= 2
        )
    )
    inventory_facts = tuple(
        fact for section in inventory.sections for fact in section.facts
    )
    ordinary_claims = tuple(
        claim for section in synthesis.sections[1:] for claim in section.claims
    )

    assert inventory_facts == expected_publishable
    assert len({fact.fact_id for fact in inventory_facts}) == len(inventory_facts)
    assert tuple(claim.fact_ids[0] for claim in ordinary_claims) == tuple(
        fact.fact_id for fact in expected_publishable
    )
    assert all(len(claim.fact_ids) == 1 for claim in ordinary_claims)
    assert len(ordinary_claims) == 12
    assert (
        len(tuple(claim for section in synthesis.sections for claim in section.claims))
        == 16
    )

    facts_by_id = {fact.fact_id: fact for fact in facts}
    for section in synthesis.sections[1:]:
        for ordinal, claim in enumerate(section.claims, start=1):
            fact = facts_by_id[claim.fact_ids[0]]
            assert claim.title == f"{titles[section.section_id]} finding {ordinal}"
            assert claim.statement == fact.statement
            assert claim.classification == fact.classification
            assert claim.importance == (
                "primary"
                if fact.fact_id in set(selection.primary_fact_ids)
                else "supporting"
            )
        if section.status == "available":
            assert section.summary == section.claims[0].statement
            assert section.limitation is None
        else:
            assert section.summary is None
            assert section.claims == ()
            assert section.limitation is not None

    serialized = json.dumps(synthesis.model_dump(mode="json"), sort_keys=True)
    for internal in (
        "primary_fact_ids",
        "primary_candidates",
        "section_plans",
        "draft-",
    ):
        assert internal not in serialized
    for score in ("adequacy", "completeness", "credibility", "quality", "usefulness"):
        assert score not in serialized


def test_selector_order_never_reorders_claims_executive_or_top_membership() -> None:
    selection = load_selection()
    reversed_selection = ReportFactSelectionPlan(
        primary_fact_ids=tuple(reversed(selection.primary_fact_ids))
    )
    first = _project(selection)
    second = _project(reversed_selection)

    assert first == second
    ordinary_primary_ids = tuple(
        claim.fact_ids[0]
        for section in first.sections[1:]
        for claim in section.claims
        if claim.importance == "primary"
    )
    executive_ids = tuple(claim.fact_ids[0] for claim in first.sections[0].claims)
    assert ordinary_primary_ids == executive_ids
    assert set(ordinary_primary_ids) == set(selection.primary_fact_ids)
    assert executive_ids != reversed_selection.primary_fact_ids
    assert all(claim.importance == "supporting" for claim in first.sections[0].claims)
    assert first.sections[0].summary == first.sections[0].claims[0].statement


def test_profile_fact_allocation_and_limitation_metadata_are_structural() -> None:
    _, _, facts = _contracts()
    profile = facts[0].model_copy(
        update={
            "statement": (
                "Strength and product positioning limitation keywords remain "
                "profile data."
            )
        }
    )
    selection = ReportFactSelectionPlan(primary_fact_ids=(profile.fact_id,))
    synthesis = _project(selection, facts=(profile,))

    assert _section(synthesis, "game_profile").status == "available"
    for section_id in (
        "product_positioning",
        "strengths",
        "evidence_and_limitations",
    ):
        section = _section(synthesis, section_id)
        assert section.status == "insufficient_evidence"
        assert section.claims == ()
    assert profile.limitation is not None
    assert tuple(
        claim.fact_ids[0]
        for section in synthesis.sections[1:]
        for claim in section.claims
    ) == (profile.fact_id,)

    invalid_repair = ReportFactSelectionPlan.model_construct(
        primary_fact_ids=("fact-ffffffffffff",)
    )
    _assert_invalid(
        lambda: project_report_fact_selection(
            _inventory(facts=(profile,)),
            invalid_repair,
            GENERAL_REPORT_SECTION_CONTRACT,
        )
    )


def test_structural_status_priority_uses_typed_facts_then_conflict_then_coverage() -> (
    None
):
    _, _, facts = _contracts()
    profile = facts[0]
    blocked_risk = next(fact for fact in facts if fact.fact_type == "risk_signal")

    conflict = _inventory(facts=(profile, blocked_risk))
    conflict_section = next(
        section
        for section in conflict.sections
        if section.section_id == "opportunities_and_risks"
    )
    assert conflict_section.status == "conflicting_sources"
    assert conflict_section.facts == ()

    outcomes: tuple[tuple[SectionCoverageOutcome, str], ...] = (
        ("collected", "insufficient_evidence"),
        ("not_collected", "not_collected"),
        ("source_unavailable", "source_unavailable"),
    )
    for outcome, expected in outcomes:
        coverage = _replace_coverage(
            collected_report_coverage(),
            "recent_developments",
            outcome,
        )
        inventory = _inventory(facts=(profile,), coverage=coverage)
        section = next(
            item
            for item in inventory.sections
            if item.section_id == "recent_developments"
        )
        assert section.status == expected

    not_collected = _replace_coverage(
        collected_report_coverage(),
        "game_profile",
        "not_collected",
    )
    assert _inventory(facts=(profile,), coverage=not_collected).sections[0].status == (
        "available"
    )


def test_conflict_and_inference_publishability_are_deterministic() -> None:
    _, _, facts = _contracts()
    opportunity = next(fact for fact in facts if fact.fact_type == "opportunity_signal")
    blocked = next(fact for fact in facts if fact.conflict_group is not None)
    inventory = _inventory()

    assert opportunity.classification == "analysis_inference"
    assert (
        len({reference.source_id for reference in opportunity.source_references}) == 2
    )
    assert any(
        opportunity.fact_id == fact.fact_id
        for section in inventory.sections
        for fact in section.facts
    )
    assert opportunity.fact_id not in {
        candidate.fact_id for candidate in inventory.primary_candidates
    }
    assert blocked.fact_id not in {
        fact.fact_id for section in inventory.sections for fact in section.facts
    }
    synthesis = _project()
    inference_claim = next(
        claim
        for section in synthesis.sections
        for claim in section.claims
        if claim.fact_ids == (opportunity.fact_id,)
    )
    assert inference_claim.importance == "supporting"

    one_source = opportunity.model_copy(
        update={"source_references": opportunity.source_references[:1]}
    )
    changed = tuple(
        one_source if fact.fact_id == opportunity.fact_id else fact for fact in facts
    )
    changed_inventory = _inventory(facts=changed)
    assert opportunity.fact_id not in {
        fact.fact_id for section in changed_inventory.sections for fact in section.facts
    }


def test_inventory_enforces_ordinary_fact_budget_before_selection() -> None:
    one = _inventory(facts=_seed_facts(1))
    assert sum(len(section.facts) for section in one.sections) == 1
    forty_three = _inventory(facts=_seed_facts(43))
    assert sum(len(section.facts) for section in forty_three.sections) == 43
    selection = ReportFactSelectionPlan(
        primary_fact_ids=tuple(
            candidate.fact_id for candidate in forty_three.primary_candidates[:5]
        )
    )
    synthesis = project_report_fact_selection(
        forty_three,
        selection,
        GENERAL_REPORT_SECTION_CONTRACT,
    )
    assert sum(len(section.claims) for section in synthesis.sections[1:]) == 43
    assert sum(len(section.claims) for section in synthesis.sections) == 48

    _, _, facts = _contracts()
    conflict_only = (next(fact for fact in facts if fact.conflict_group is not None),)
    _assert_invalid(lambda: _inventory(facts=conflict_only))
    _assert_invalid(lambda: _inventory(facts=_seed_facts(44)))


def test_publishable_inference_only_fails_without_primary_candidates() -> None:
    _, _, facts = _contracts()
    opportunity = next(fact for fact in facts if fact.fact_type == "opportunity_signal")
    _assert_invalid(lambda: _inventory(facts=(opportunity,)))


@pytest.mark.parametrize("case", ["duplicate", "unknown", "inference", "conflict"])
def test_invalid_or_ineligible_primary_membership_fails_without_repair(
    case: str,
) -> None:
    _, _, facts = _contracts()
    inventory = _inventory()
    first = inventory.primary_candidates[0].fact_id
    ids: tuple[str, ...]
    if case == "duplicate":
        ids = (first, first)
    elif case == "unknown":
        ids = ("fact-ffffffffffff",)
    elif case == "inference":
        ids = (
            next(
                fact.fact_id
                for fact in facts
                if fact.classification == "analysis_inference"
                and fact.conflict_group is None
            ),
        )
    else:
        ids = (next(fact.fact_id for fact in facts if fact.conflict_group is not None),)
    selection = ReportFactSelectionPlan.model_construct(primary_fact_ids=ids)
    _assert_invalid(
        lambda: project_report_fact_selection(
            inventory,
            selection,
            GENERAL_REPORT_SECTION_CONTRACT,
        )
    )


def test_fixed_section_order_and_fact_tuple_order_are_authoritative() -> None:
    _, _, facts = _contracts()
    first_profile, second_profile = facts[:2]
    strength = next(fact for fact in facts if fact.fact_type == "strength_signal")
    mixed = (second_profile, strength, first_profile)
    inventory = _inventory(facts=mixed)

    assert (
        tuple(section.section_id for section in inventory.sections)
        == CONTENT_SECTION_IDS
    )
    assert tuple(fact.fact_id for fact in inventory.sections[0].facts) == (
        second_profile.fact_id,
        first_profile.fact_id,
    )
    assert tuple(fact.fact_id for fact in inventory.sections[3].facts) == (
        strength.fact_id,
    )
    selection = ReportFactSelectionPlan(primary_fact_ids=(strength.fact_id,))
    synthesis = project_report_fact_selection(
        inventory,
        selection,
        GENERAL_REPORT_SECTION_CONTRACT,
    )
    assert tuple(
        claim.fact_ids[0] for claim in _section(synthesis, "game_profile").claims
    ) == (second_profile.fact_id, first_profile.fact_id)

    reordered = replace(inventory, sections=tuple(reversed(inventory.sections)))
    _assert_invalid(
        lambda: project_report_fact_selection(
            reordered,
            selection,
            GENERAL_REPORT_SECTION_CONTRACT,
        )
    )


@pytest.mark.parametrize(
    ("fact_type", "expected_section"),
    tuple(FACT_TYPE_SECTION_MATRIX.items()),
)
def test_each_validated_fact_type_has_one_lawful_section(
    fact_type: FactType,
    expected_section: ContentSectionId,
) -> None:
    assert FACT_TYPE_SECTION_MATRIX[fact_type] == expected_section
    assert tuple(FACT_TYPE_SECTION_MATRIX).count(fact_type) == 1


def test_coverage_order_matrix_and_g4_fixed_scope_remain_contractual() -> None:
    assert set(FACT_TYPE_SECTION_MATRIX) == {
        "game_profile",
        "product_positioning",
        "core_experience",
        "strength_signal",
        "weakness_signal",
        "player_feedback_signal",
        "competitor_signal",
        "recent_development",
        "opportunity_signal",
        "risk_signal",
        "next_check",
        "limitation",
    }
    assert FACT_TYPE_SECTION_MATRIX == {
        "game_profile": "game_profile",
        "product_positioning": "product_positioning",
        "core_experience": "core_experience_and_differentiation",
        "strength_signal": "strengths",
        "weakness_signal": "weaknesses_and_player_pain_points",
        "player_feedback_signal": "player_feedback_themes",
        "competitor_signal": "competitor_comparison",
        "recent_development": "recent_developments",
        "opportunity_signal": "opportunities_and_risks",
        "risk_signal": "opportunities_and_risks",
        "next_check": "agent_summary_and_next_checks",
        "limitation": "evidence_and_limitations",
    }
    coverage = collected_report_coverage()
    reordered = coverage.model_copy(
        update={"sections": tuple(reversed(coverage.sections))}
    )
    _assert_invalid(lambda: _inventory(coverage=reordered))
    assert (
        get_research_report_example("synthetic-foundation").report_coverage == coverage
    )

    g4 = selected_igdb_profile_coverage()
    assert tuple(item.section_id for item in g4.sections) == CONTENT_SECTION_IDS
    assert {
        item.section_id for item in g4.sections if item.outcome == "not_collected"
    } == {"player_feedback_themes", "competitor_comparison", "recent_developments"}


def test_unavailable_limitations_remain_fixed_python_templates() -> None:
    synthesis = _project()
    section = _section(synthesis, "agent_summary_and_next_checks")
    assert section.status == "conflicting_sources"
    assert section.summary is None
    assert section.claims == ()
    assert section.limitation == (
        "Validated facts for Agent summary and next checks conflict and do not "
        "support one publishable conclusion."
    )
