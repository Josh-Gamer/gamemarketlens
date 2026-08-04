"""Deterministic semantic-support projection contract tests."""

import json
from collections.abc import Callable
from typing import Literal

import pytest
from pydantic import ValidationError
from research_report_test_support import load_extraction, load_normalized, load_plan

from game_market_intel.llm.base import ProviderExecutionError
from game_market_intel.research_report_examples import get_research_report_example
from game_market_intel.research_reports.models import (
    ReportSynthesisContent,
    ResearchObject,
    SourceRecord,
    StructuredFact,
)
from game_market_intel.research_reports.synthesis import (
    CONTENT_SECTION_IDS,
    FACT_TYPE_SECTION_MATRIX,
    ContentSectionId,
    ReportAvailableSectionPlan,
    ReportClaimPlan,
    ReportCoveragePlan,
    ReportSectionPlan,
    ReportSynthesisPlan,
    ReportUnavailableSectionPlan,
    SectionCoverageOutcome,
    collected_report_coverage,
    project_report_synthesis_plan,
    selected_igdb_profile_coverage,
)
from game_market_intel.research_reports.validation import (
    GENERAL_REPORT_SECTION_CONTRACT,
    validate_fact_extraction,
)

UnavailableStatus = Literal[
    "insufficient_evidence",
    "not_collected",
    "source_unavailable",
    "conflicting_sources",
]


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


def _project(
    plan: ReportSynthesisPlan | None = None,
    *,
    facts: tuple[StructuredFact, ...] | None = None,
    coverage: ReportCoveragePlan | None = None,
) -> ReportSynthesisContent:
    research_object, sources, default_facts = _contracts()
    return project_report_synthesis_plan(
        research_object,
        sources,
        default_facts if facts is None else facts,
        collected_report_coverage() if coverage is None else coverage,
        load_plan() if plan is None else plan,
        GENERAL_REPORT_SECTION_CONTRACT,
    )


def _replace_section(
    plan: ReportSynthesisPlan,
    index: int,
    section: ReportSectionPlan,
) -> ReportSynthesisPlan:
    sections = list(plan.section_plans)
    sections[index] = section
    return plan.model_copy(update={"section_plans": tuple(sections)})


def _replace_coverage(
    coverage: ReportCoveragePlan,
    section_id: ContentSectionId,
    outcome: SectionCoverageOutcome,
) -> ReportCoveragePlan:
    sections = tuple(
        item.model_copy(update={"outcome": outcome})
        if item.section_id == section_id
        else item
        for item in coverage.sections
    )
    return coverage.model_copy(update={"sections": sections})


def _assert_invalid(call: Callable[[], object]) -> None:
    with pytest.raises(ProviderExecutionError) as error:
        call()
    assert str(error.value) == INVALID_PLAN


def test_projection_owns_all_public_semantics_and_preserves_plan_order() -> None:
    plan = load_plan()
    synthesis = _project(plan)
    _, _, facts = _contracts()
    facts_by_id = {fact.fact_id: fact for fact in facts}
    titles = {
        definition.section_id: definition.title
        for definition in GENERAL_REPORT_SECTION_CONTRACT
    }
    sections_by_id = {section.section_id: section for section in synthesis.sections}
    primary_membership = set(plan.primary_claim_keys)
    expected_primary = []

    assert tuple(section.section_id for section in synthesis.sections) == (
        "executive_summary",
        *CONTENT_SECTION_IDS,
    )
    for section_plan in plan.section_plans:
        section = sections_by_id[section_plan.section_id]
        assert section.status == section_plan.status
        for ordinal, (claim_plan, claim) in enumerate(
            zip(section_plan.claims, section.claims, strict=True),
            start=1,
        ):
            fact = facts_by_id[claim_plan.fact_id]
            assert claim.title == f"{titles[section.section_id]} finding {ordinal}"
            assert claim.statement == fact.statement
            assert claim.classification == fact.classification
            assert claim.fact_ids == (fact.fact_id,)
            assert claim.importance == (
                "primary"
                if claim_plan.claim_key in primary_membership
                else "supporting"
            )
            if claim.importance == "primary":
                expected_primary.append(claim)
        if section.status == "available":
            assert section.summary == section.claims[0].statement
            assert section.limitation is None
        else:
            assert section.summary is None
            assert section.claims == ()

    executive = synthesis.sections[0]
    assert executive.summary == expected_primary[0].statement
    assert len(executive.claims) == len(expected_primary)
    for ordinal, (derived, ordinary) in enumerate(
        zip(executive.claims, expected_primary, strict=True),
        start=1,
    ):
        assert derived.title == f"Executive summary finding {ordinal}"
        assert derived.statement == ordinary.statement
        assert derived.classification == ordinary.classification
        assert derived.fact_ids == ordinary.fact_ids
        assert derived.importance == "supporting"

    serialized = json.dumps(synthesis.model_dump(mode="json"), sort_keys=True)
    assert "draft-" not in serialized
    assert (
        len([claim for section in synthesis.sections[1:] for claim in section.claims])
        <= 43
    )
    assert (
        len([claim for section in synthesis.sections for claim in section.claims]) <= 48
    )


def test_unavailable_limitations_are_fixed_python_templates() -> None:
    synthesis = _project()
    section = synthesis.sections[10]
    assert section.section_id == "agent_summary_and_next_checks"
    assert section.status == "conflicting_sources"
    assert section.limitation == (
        "Validated facts for Agent summary and next checks conflict and do not "
        "support one publishable conclusion."
    )


@pytest.mark.parametrize(
    "mutation",
    [
        lambda plan: plan.model_copy(
            update={"section_plans": tuple(reversed(plan.section_plans))}
        ),
        lambda plan: plan.model_copy(
            update={
                "section_plans": (
                    plan.section_plans[0],
                    plan.section_plans[0],
                    *plan.section_plans[2:],
                )
            }
        ),
    ],
)
def test_projection_rejects_reordered_or_duplicate_sections(
    mutation: Callable[[ReportSynthesisPlan], ReportSynthesisPlan],
) -> None:
    _assert_invalid(lambda: _project(mutation(load_plan())))


def test_plan_schema_rejects_missing_extra_sections_and_provider_prose() -> None:
    payload = load_plan().model_dump(mode="python")
    for sections in (
        payload["section_plans"][:-1],
        (*payload["section_plans"], payload["section_plans"][0]),
    ):
        candidate = {**payload, "section_plans": sections}
        with pytest.raises(ValidationError):
            ReportSynthesisPlan.model_validate(candidate)

    candidate = load_plan().model_dump(mode="python")
    candidate["section_plans"][0]["summary"] = "Provider prose must not cross."
    candidate["section_plans"][0]["claims"][0]["statement"] = "Invented conclusion."
    with pytest.raises(ValidationError):
        ReportSynthesisPlan.model_validate(candidate)


@pytest.mark.parametrize(
    "case", ["duplicate_key", "duplicate_fact", "unknown_fact", "wrong_section"]
)
def test_projection_rejects_invalid_claim_references(case: str) -> None:
    plan = load_plan()
    first = plan.section_plans[0]
    second = plan.section_plans[1]
    assert isinstance(first, ReportAvailableSectionPlan)
    assert isinstance(second, ReportAvailableSectionPlan)
    if case == "duplicate_key":
        changed = second.model_copy(
            update={
                "claims": (
                    second.claims[0].model_copy(
                        update={"claim_key": first.claims[0].claim_key}
                    ),
                )
            }
        )
    elif case == "duplicate_fact":
        changed = second.model_copy(
            update={
                "claims": (
                    second.claims[0].model_copy(
                        update={"fact_id": first.claims[0].fact_id}
                    ),
                )
            }
        )
    elif case == "unknown_fact":
        changed = second.model_copy(
            update={
                "claims": (
                    second.claims[0].model_copy(
                        update={"fact_id": "fact-ffffffffffff"}
                    ),
                )
            }
        )
    else:
        changed = second.model_copy(update={"claims": (first.claims[0],)})
    _assert_invalid(lambda: _project(_replace_section(plan, 1, changed)))


@pytest.mark.parametrize(
    "keys", [("draft-unknown",), ("draft-game-profile-1", "draft-game-profile-1")]
)
def test_projection_rejects_unknown_or_duplicate_primary_selectors(
    keys: tuple[str, ...],
) -> None:
    plan = load_plan().model_copy(update={"primary_claim_keys": keys})
    _assert_invalid(lambda: _project(plan))


def test_two_source_inference_is_supporting_and_one_source_or_primary_is_rejected() -> (
    None
):
    plan = load_plan()
    _, _, facts = _contracts()
    opportunity = next(fact for fact in facts if fact.fact_type == "opportunity_signal")
    projected = _project(plan)
    claim = next(
        claim
        for section in projected.sections
        for claim in section.claims
        if claim.fact_ids == (opportunity.fact_id,)
    )
    assert claim.classification == "analysis_inference"
    assert claim.importance == "supporting"

    one_source = opportunity.model_copy(
        update={"source_references": opportunity.source_references[:1]}
    )
    one_source_facts = tuple(
        one_source if fact.fact_id == opportunity.fact_id else fact for fact in facts
    )
    _assert_invalid(lambda: _project(plan, facts=one_source_facts))

    primary_plan = plan.model_copy(
        update={"primary_claim_keys": ("draft-opportunity-1",)}
    )
    _assert_invalid(lambda: _project(primary_plan))


def test_conflict_blocked_fact_cannot_be_published() -> None:
    plan = load_plan()
    _, _, facts = _contracts()
    opportunity = next(fact for fact in facts if fact.fact_type == "opportunity_signal")
    blocked = opportunity.model_copy(update={"conflict_group": "blocked-opportunity"})
    changed_facts = tuple(
        blocked if fact.fact_id == opportunity.fact_id else fact for fact in facts
    )
    _assert_invalid(lambda: _project(plan, facts=changed_facts))


def _without_recent_development(
    status: UnavailableStatus,
    outcome: SectionCoverageOutcome,
) -> tuple[ReportSynthesisPlan, tuple[StructuredFact, ...], ReportCoveragePlan]:
    plan = load_plan()
    _, _, facts = _contracts()
    recent_index = CONTENT_SECTION_IDS.index("recent_developments")
    changed_plan = _replace_section(
        plan,
        recent_index,
        ReportUnavailableSectionPlan(
            section_id="recent_developments",
            status=status,
            claims=(),
        ),
    )
    changed_plan = changed_plan.model_copy(
        update={
            "primary_claim_keys": tuple(
                key
                for key in changed_plan.primary_claim_keys
                if key != "draft-recent-development-1"
            )
        }
    )
    changed_facts = tuple(
        fact for fact in facts if fact.fact_type != "recent_development"
    )
    changed_coverage = _replace_coverage(
        collected_report_coverage(),
        "recent_developments",
        outcome,
    )
    return changed_plan, changed_facts, changed_coverage


@pytest.mark.parametrize(
    ("status", "outcome", "expected_limitation"),
    [
        (
            "insufficient_evidence",
            "collected",
            (
                "Validated facts do not support a publishable Recent developments "
                "claim for this run."
            ),
        ),
        (
            "not_collected",
            "not_collected",
            (
                "The current research scope did not collect material for Recent "
                "developments."
            ),
        ),
        (
            "source_unavailable",
            "source_unavailable",
            "Planned material for Recent developments was unavailable in this run.",
        ),
    ],
)
def test_coverage_justifies_each_nonconflict_unavailable_status(
    status: UnavailableStatus,
    outcome: SectionCoverageOutcome,
    expected_limitation: str,
) -> None:
    plan, facts, coverage = _without_recent_development(status, outcome)
    result = _project(plan, facts=facts, coverage=coverage)
    section = result.sections[CONTENT_SECTION_IDS.index("recent_developments") + 1]
    assert section.status == status
    assert section.limitation == expected_limitation


@pytest.mark.parametrize(
    ("status", "outcome"),
    [
        ("source_unavailable", "collected"),
        ("not_collected", "collected"),
        ("insufficient_evidence", "source_unavailable"),
        ("insufficient_evidence", "not_collected"),
        ("conflicting_sources", "collected"),
    ],
)
def test_coverage_status_mismatches_fail_closed(
    status: UnavailableStatus,
    outcome: SectionCoverageOutcome,
) -> None:
    plan, facts, coverage = _without_recent_development(status, outcome)
    _assert_invalid(lambda: _project(plan, facts=facts, coverage=coverage))


def test_status_priority_prefers_publishable_then_conflict_then_coverage() -> None:
    plan = load_plan()
    not_collected_recent = _replace_coverage(
        collected_report_coverage(), "recent_developments", "not_collected"
    )
    assert (
        _project(plan, coverage=not_collected_recent).sections[8].status == "available"
    )

    source_failed_agent = _replace_coverage(
        collected_report_coverage(),
        "agent_summary_and_next_checks",
        "source_unavailable",
    )
    assert (
        _project(plan, coverage=source_failed_agent).sections[10].status
        == "conflicting_sources"
    )

    unavailable = plan.section_plans[7].model_copy(
        update={"status": "source_unavailable", "claims": ()}
    )
    _assert_invalid(
        lambda: _project(
            _replace_section(plan, 7, unavailable), coverage=not_collected_recent
        )
    )


def test_coverage_order_and_g4_fixed_scope_are_contractual() -> None:
    coverage = collected_report_coverage()
    reordered = coverage.model_copy(
        update={"sections": tuple(reversed(coverage.sections))}
    )
    _assert_invalid(lambda: _project(coverage=reordered))

    assert (
        get_research_report_example("synthetic-foundation").report_coverage
        == collected_report_coverage()
    )

    g4 = selected_igdb_profile_coverage()
    assert tuple(item.section_id for item in g4.sections) == CONTENT_SECTION_IDS
    assert {
        item.section_id for item in g4.sections if item.outcome == "not_collected"
    } == {"player_feedback_themes", "competitor_comparison", "recent_developments"}
    assert all(
        item.outcome == "collected"
        for item in g4.sections
        if item.section_id
        not in {
            "player_feedback_themes",
            "competitor_comparison",
            "recent_developments",
        }
    )


@pytest.mark.parametrize(
    "forbidden_phrase",
    [
        "direct sequel and core entry",
        "genre mix differentiates product positioning",
        "perspectives diversify player experience",
        "stands out",
        "innovation",
        "free-text section-summary positioning or evaluation",
    ],
)
def test_provider_authored_semantic_overreach_has_no_publication_surface(
    forbidden_phrase: str,
) -> None:
    payload = load_plan().model_dump(mode="python")
    payload["section_plans"][0]["summary"] = forbidden_phrase
    with pytest.raises(ValidationError):
        ReportSynthesisPlan.model_validate(payload)
    assert forbidden_phrase not in json.dumps(
        _project().model_dump(mode="json"),
        ensure_ascii=False,
    )


def test_fact_type_matrix_is_exact_and_semantic_overreach_has_no_bypass() -> None:
    assert set(FACT_TYPE_SECTION_MATRIX.values()) == set(CONTENT_SECTION_IDS)
    assert FACT_TYPE_SECTION_MATRIX["game_profile"] == "game_profile"
    assert (
        FACT_TYPE_SECTION_MATRIX["core_experience"]
        == "core_experience_and_differentiation"
    )
    assert FACT_TYPE_SECTION_MATRIX["strength_signal"] == "strengths"
    assert FACT_TYPE_SECTION_MATRIX["limitation"] == "evidence_and_limitations"

    plan = load_plan()
    game_claim = plan.section_plans[0].claims[0]
    positioning = plan.section_plans[1]
    assert isinstance(positioning, ReportAvailableSectionPlan)
    overreach = positioning.model_copy(
        update={"claims": (game_claim,), "status": "available"}
    )
    _assert_invalid(lambda: _project(_replace_section(plan, 1, overreach)))


def test_claim_budget_allows_exactly_43_ordinary_and_48_public_claims() -> None:
    research_object, sources, facts = _contracts()
    seed = facts[0]
    synthetic_facts = tuple(
        seed.model_copy(update={"fact_id": f"fact-{index:012x}"}) for index in range(43)
    )
    claims = tuple(
        ReportClaimPlan(
            claim_key=f"draft-budget-{index}",
            fact_id=fact.fact_id,
        )
        for index, fact in enumerate(synthetic_facts)
    )
    sections: tuple[ReportSectionPlan, ...] = (
        ReportAvailableSectionPlan(
            section_id="game_profile",
            status="available",
            claims=claims,
        ),
        *(
            ReportUnavailableSectionPlan(
                section_id=section_id,
                status="insufficient_evidence",
                claims=(),
            )
            for section_id in CONTENT_SECTION_IDS[1:]
        ),
    )
    plan = ReportSynthesisPlan(
        section_plans=sections,
        primary_claim_keys=tuple(claim.claim_key for claim in claims[:5]),
    )
    result = project_report_synthesis_plan(
        research_object,
        sources,
        synthetic_facts,
        collected_report_coverage(),
        plan,
        GENERAL_REPORT_SECTION_CONTRACT,
    )
    assert sum(len(section.claims) for section in result.sections[1:]) == 43
    assert sum(len(section.claims) for section in result.sections) == 48

    with pytest.raises(ValidationError):
        ReportAvailableSectionPlan(
            section_id="game_profile",
            status="available",
            claims=(
                *claims,
                claims[0].model_copy(update={"claim_key": "draft-budget-43"}),
            ),
        )
