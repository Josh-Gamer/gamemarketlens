"""Provider-neutral planning and deterministic public-report projection."""

from typing import Annotated, Literal, NoReturn

from pydantic import BeforeValidator, ConfigDict, Field

from game_market_intel.llm.base import ProviderExecutionError
from game_market_intel.models import ContractModel
from game_market_intel.research_reports.models import (
    ClaimDraft,
    FactId,
    FactType,
    ReportSectionDefinition,
    ReportSectionDraft,
    ReportSynthesisContent,
    ResearchObject,
    SectionStatus,
    SourceRecord,
    StructuredFact,
)

ContentSectionId = Literal[
    "game_profile",
    "product_positioning",
    "core_experience_and_differentiation",
    "strengths",
    "weaknesses_and_player_pain_points",
    "player_feedback_themes",
    "competitor_comparison",
    "recent_developments",
    "opportunities_and_risks",
    "agent_summary_and_next_checks",
    "evidence_and_limitations",
]
SectionCoverageOutcome = Literal[
    "collected",
    "not_collected",
    "source_unavailable",
]

CONTENT_SECTION_IDS: tuple[ContentSectionId, ...] = (
    "game_profile",
    "product_positioning",
    "core_experience_and_differentiation",
    "strengths",
    "weaknesses_and_player_pain_points",
    "player_feedback_themes",
    "competitor_comparison",
    "recent_developments",
    "opportunities_and_risks",
    "agent_summary_and_next_checks",
    "evidence_and_limitations",
)

FACT_TYPE_SECTION_MATRIX: dict[FactType, ContentSectionId] = {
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

_PROJECTION_INVALID_MESSAGE = (
    "The report-synthesis plan did not satisfy the required structured contract."
)
_UNAVAILABLE_LIMITATION_TEMPLATES: dict[SectionStatus, str] = {
    "insufficient_evidence": (
        "Validated facts do not support a publishable {title} claim for this run."
    ),
    "not_collected": (
        "The current research scope did not collect material for {title}."
    ),
    "source_unavailable": ("Planned material for {title} was unavailable in this run."),
    "conflicting_sources": (
        "Validated facts for {title} conflict and do not support one publishable "
        "conclusion."
    ),
}


class _InternalSynthesisModel(ContractModel):
    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        strict=True,
        str_strip_whitespace=True,
    )


def _reject_claim_key_surrounding_whitespace(value: object) -> object:
    if isinstance(value, str) and value != value.strip():
        raise ValueError("temporary claim keys cannot contain surrounding whitespace")
    return value


ReportClaimKey = Annotated[
    str,
    Field(
        min_length=1,
        max_length=80,
        pattern=r"^draft-[a-z0-9]+(?:-[a-z0-9]+)*$",
    ),
    BeforeValidator(_reject_claim_key_surrounding_whitespace),
]


class ReportClaimPlan(_InternalSynthesisModel):
    claim_key: ReportClaimKey
    fact_id: FactId


class ReportAvailableSectionPlan(_InternalSynthesisModel):
    section_id: ContentSectionId
    status: Literal["available"]
    claims: tuple[ReportClaimPlan, ...] = Field(min_length=1, max_length=43)


class ReportUnavailableSectionPlan(_InternalSynthesisModel):
    section_id: ContentSectionId
    status: Literal[
        "insufficient_evidence",
        "not_collected",
        "source_unavailable",
        "conflicting_sources",
    ]
    claims: tuple[ReportClaimPlan, ...] = Field(max_length=0)


# A plain union intentionally emits supported nested ``anyOf``.
ReportSectionPlan = ReportAvailableSectionPlan | ReportUnavailableSectionPlan


class ReportSynthesisPlan(_InternalSynthesisModel):
    section_plans: tuple[ReportSectionPlan, ...] = Field(
        min_length=11,
        max_length=11,
    )
    primary_claim_keys: tuple[ReportClaimKey, ...] = Field(
        min_length=1,
        max_length=5,
    )


class ReportSectionCoverage(_InternalSynthesisModel):
    section_id: ContentSectionId
    outcome: SectionCoverageOutcome


class ReportCoveragePlan(_InternalSynthesisModel):
    sections: tuple[ReportSectionCoverage, ...] = Field(
        min_length=11,
        max_length=11,
    )


def collected_report_coverage() -> ReportCoveragePlan:
    """Return the registry-owned all-in-scope checked-in example coverage."""

    return ReportCoveragePlan(
        sections=tuple(
            ReportSectionCoverage(section_id=section_id, outcome="collected")
            for section_id in CONTENT_SECTION_IDS
        )
    )


def selected_igdb_profile_coverage() -> ReportCoveragePlan:
    """Return the fixed one-source selected IGDB game-profile coverage."""

    not_collected = {
        "player_feedback_themes",
        "competitor_comparison",
        "recent_developments",
    }
    return ReportCoveragePlan(
        sections=tuple(
            ReportSectionCoverage(
                section_id=section_id,
                outcome=(
                    "not_collected" if section_id in not_collected else "collected"
                ),
            )
            for section_id in CONTENT_SECTION_IDS
        )
    )


def _fail_projection() -> NoReturn:
    raise ProviderExecutionError(_PROJECTION_INVALID_MESSAGE)


def _validate_fixed_order(
    plan: ReportSynthesisPlan,
    coverage: ReportCoveragePlan,
) -> None:
    if tuple(section.section_id for section in plan.section_plans) != (
        CONTENT_SECTION_IDS
    ):
        _fail_projection()
    if tuple(section.section_id for section in coverage.sections) != (
        CONTENT_SECTION_IDS
    ):
        _fail_projection()


def _validate_sources_and_facts(
    research_object: ResearchObject,
    source_records: tuple[SourceRecord, ...],
    facts: tuple[StructuredFact, ...],
) -> tuple[dict[str, SourceRecord], dict[str, StructuredFact]]:
    sources_by_id = {source.source_id: source for source in source_records}
    facts_by_id = {fact.fact_id: fact for fact in facts}
    if len(sources_by_id) != len(source_records) or len(facts_by_id) != len(facts):
        _fail_projection()
    for source in source_records:
        if (
            source.research_object_id != research_object.research_object_id
            or source.research_object_revision != research_object.revision
        ):
            _fail_projection()
    for fact in facts:
        if (
            fact.research_object_id != research_object.research_object_id
            or fact.research_object_revision != research_object.revision
        ):
            _fail_projection()
        if any(
            reference.source_id not in sources_by_id
            for reference in fact.source_references
        ):
            _fail_projection()
    return sources_by_id, facts_by_id


def _fact_is_publishable(fact: StructuredFact) -> bool:
    if fact.conflict_group is not None:
        return False
    if fact.classification != "analysis_inference":
        return True
    return len({reference.source_id for reference in fact.source_references}) >= 2


def _expected_section_status(
    section_id: ContentSectionId,
    facts: tuple[StructuredFact, ...],
    coverage_outcome: SectionCoverageOutcome,
) -> SectionStatus:
    relevant = tuple(
        fact for fact in facts if FACT_TYPE_SECTION_MATRIX[fact.fact_type] == section_id
    )
    if any(_fact_is_publishable(fact) for fact in relevant):
        return "available"
    if any(fact.conflict_group is not None for fact in relevant):
        return "conflicting_sources"
    if coverage_outcome == "source_unavailable":
        return "source_unavailable"
    if coverage_outcome == "not_collected":
        return "not_collected"
    return "insufficient_evidence"


def project_report_synthesis_plan(
    research_object: ResearchObject,
    source_records: tuple[SourceRecord, ...],
    facts: tuple[StructuredFact, ...],
    coverage: ReportCoveragePlan,
    plan: ReportSynthesisPlan,
    section_contract: tuple[ReportSectionDefinition, ...],
) -> ReportSynthesisContent:
    """Validate one provider plan and deterministically construct public prose."""

    _validate_fixed_order(plan, coverage)
    if tuple(definition.section_id for definition in section_contract) != (
        "executive_summary",
        *CONTENT_SECTION_IDS,
    ):
        _fail_projection()
    _, facts_by_id = _validate_sources_and_facts(
        research_object,
        source_records,
        facts,
    )

    claims_by_key: dict[str, ReportClaimPlan] = {}
    used_fact_ids: set[str] = set()
    ordinary_claim_count = 0
    for section in plan.section_plans:
        for claim in section.claims:
            ordinary_claim_count += 1
            if claim.claim_key in claims_by_key or claim.fact_id in used_fact_ids:
                _fail_projection()
            fact = facts_by_id.get(claim.fact_id)
            if fact is None:
                _fail_projection()
            if FACT_TYPE_SECTION_MATRIX[fact.fact_type] != section.section_id:
                _fail_projection()
            if not _fact_is_publishable(fact):
                _fail_projection()
            claims_by_key[claim.claim_key] = claim
            used_fact_ids.add(claim.fact_id)
    if not 1 <= ordinary_claim_count <= 43:
        _fail_projection()

    primary_keys = plan.primary_claim_keys
    if len(primary_keys) != len(set(primary_keys)):
        _fail_projection()
    if any(key not in claims_by_key for key in primary_keys):
        _fail_projection()
    primary_membership = set(primary_keys)

    titles = {
        definition.section_id: definition.title for definition in section_contract
    }
    coverage_by_section = {item.section_id: item.outcome for item in coverage.sections}
    ordinary_sections: list[ReportSectionDraft] = []
    ordinary_primary_claims: list[ClaimDraft] = []
    for section in plan.section_plans:
        expected_status = _expected_section_status(
            section.section_id,
            facts,
            coverage_by_section[section.section_id],
        )
        if section.status != expected_status:
            _fail_projection()
        projected_claims: list[ClaimDraft] = []
        for ordinal, claim in enumerate(section.claims, start=1):
            fact = facts_by_id[claim.fact_id]
            if (
                fact.classification == "analysis_inference"
                and claim.claim_key in primary_membership
            ):
                _fail_projection()
            projected = ClaimDraft(
                title=f"{titles[section.section_id]} finding {ordinal}",
                statement=fact.statement,
                classification=fact.classification,
                fact_ids=(fact.fact_id,),
                importance=(
                    "primary" if claim.claim_key in primary_membership else "supporting"
                ),
            )
            projected_claims.append(projected)
            if projected.importance == "primary":
                ordinary_primary_claims.append(projected)
        if section.status == "available":
            if not projected_claims:
                _fail_projection()
            ordinary_sections.append(
                ReportSectionDraft(
                    section_id=section.section_id,
                    status="available",
                    summary=projected_claims[0].statement,
                    limitation=None,
                    claims=tuple(projected_claims),
                )
            )
        else:
            if projected_claims:
                _fail_projection()
            ordinary_sections.append(
                ReportSectionDraft(
                    section_id=section.section_id,
                    status=section.status,
                    summary=None,
                    limitation=_UNAVAILABLE_LIMITATION_TEMPLATES[section.status].format(
                        title=titles[section.section_id]
                    ),
                    claims=(),
                )
            )

    if not 1 <= len(ordinary_primary_claims) <= 5:
        _fail_projection()
    executive_claims = tuple(
        ClaimDraft(
            title=f"Executive summary finding {ordinal}",
            statement=claim.statement,
            classification=claim.classification,
            fact_ids=claim.fact_ids,
            importance="supporting",
        )
        for ordinal, claim in enumerate(ordinary_primary_claims, start=1)
    )
    if ordinary_claim_count + len(executive_claims) > 48:
        _fail_projection()
    executive_section = ReportSectionDraft(
        section_id="executive_summary",
        status="available",
        summary=executive_claims[0].statement,
        limitation=None,
        claims=executive_claims,
    )
    return ReportSynthesisContent(
        sections=(executive_section, *ordinary_sections),
    )
