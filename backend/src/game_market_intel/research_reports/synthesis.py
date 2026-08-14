"""Provider-neutral fact selection and deterministic public-report projection."""

from dataclasses import dataclass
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


def _reject_fact_id_surrounding_whitespace(value: object) -> object:
    if isinstance(value, str) and value != value.strip():
        raise ValueError("selected fact IDs cannot contain surrounding whitespace")
    return value


ReportSelectionFactId = Annotated[
    FactId,
    BeforeValidator(_reject_fact_id_surrounding_whitespace),
]
PrimaryFactClassification = Literal["observation", "quotation_summary"]


class ReportPrimaryFactCandidate(_InternalSynthesisModel):
    fact_id: FactId
    section_id: ContentSectionId
    subject: str = Field(min_length=1, max_length=200)
    statement: str = Field(min_length=1, max_length=800)
    classification: PrimaryFactClassification
    distinct_source_count: int = Field(ge=1, le=8)
    limitation: str | None = Field(default=None, min_length=1, max_length=500)


class ReportFactSelectionPlan(_InternalSynthesisModel):
    primary_fact_ids: tuple[ReportSelectionFactId, ...] = Field(
        min_length=1,
        max_length=5,
    )


@dataclass(frozen=True)
class ReportSectionProjection:
    section_id: ContentSectionId
    status: SectionStatus
    facts: tuple[StructuredFact, ...]


@dataclass(frozen=True)
class ReportProjectionInventory:
    sections: tuple[ReportSectionProjection, ...]
    primary_candidates: tuple[ReportPrimaryFactCandidate, ...]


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


def selected_wikidata_profile_coverage() -> ReportCoveragePlan:
    """Return the fixed one-source exact-QID Wikidata profile coverage."""

    collected = {
        "game_profile",
        "product_positioning",
        "core_experience_and_differentiation",
        "evidence_and_limitations",
    }
    return ReportCoveragePlan(
        sections=tuple(
            ReportSectionCoverage(
                section_id=section_id,
                outcome="collected" if section_id in collected else "not_collected",
            )
            for section_id in CONTENT_SECTION_IDS
        )
    )


def selected_igdb_steam_store_coverage() -> ReportCoveragePlan:
    """Return the fixed limited IGDB plus Steam Store coverage."""

    not_collected = {
        "strengths",
        "weaknesses_and_player_pain_points",
        "player_feedback_themes",
        "competitor_comparison",
        "recent_developments",
        "opportunities_and_risks",
        "agent_summary_and_next_checks",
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


def selected_igdb_steam_player_feedback_coverage(
    *, any_review_pair_collected: bool
) -> ReportCoveragePlan:
    """Return the G10B attempted-review coverage for actual pair availability."""

    review_outcome: SectionCoverageOutcome = (
        "collected" if any_review_pair_collected else "source_unavailable"
    )
    review_sections = {
        "strengths",
        "weaknesses_and_player_pain_points",
        "player_feedback_themes",
    }
    not_collected = {
        "competitor_comparison",
        "recent_developments",
        "opportunities_and_risks",
        "agent_summary_and_next_checks",
    }
    return ReportCoveragePlan(
        sections=tuple(
            ReportSectionCoverage(
                section_id=section_id,
                outcome=(
                    review_outcome
                    if section_id in review_sections
                    else "not_collected"
                    if section_id in not_collected
                    else "collected"
                ),
            )
            for section_id in CONTENT_SECTION_IDS
        )
    )


def _fail_projection() -> NoReturn:
    raise ProviderExecutionError(_PROJECTION_INVALID_MESSAGE)


def _validate_fixed_order(
    coverage: ReportCoveragePlan,
    section_contract: tuple[ReportSectionDefinition, ...],
) -> None:
    if tuple(section.section_id for section in coverage.sections) != (
        CONTENT_SECTION_IDS
    ):
        _fail_projection()
    if tuple(definition.section_id for definition in section_contract) != (
        "executive_summary",
        *CONTENT_SECTION_IDS,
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


def build_report_projection_inventory(
    research_object: ResearchObject,
    source_records: tuple[SourceRecord, ...],
    facts: tuple[StructuredFact, ...],
    coverage: ReportCoveragePlan,
    section_contract: tuple[ReportSectionDefinition, ...],
) -> ReportProjectionInventory:
    """Build the sole deterministic ordinary-fact inventory before selection."""

    _validate_fixed_order(coverage, section_contract)
    _validate_sources_and_facts(
        research_object,
        source_records,
        facts,
    )
    coverage_by_section = {item.section_id: item.outcome for item in coverage.sections}
    sections: list[ReportSectionProjection] = []
    primary_candidates: list[ReportPrimaryFactCandidate] = []
    ordinary_fact_count = 0
    for section_id in CONTENT_SECTION_IDS:
        relevant = tuple(
            fact
            for fact in facts
            if FACT_TYPE_SECTION_MATRIX[fact.fact_type] == section_id
        )
        publishable = tuple(fact for fact in relevant if _fact_is_publishable(fact))
        ordinary_fact_count += len(publishable)
        sections.append(
            ReportSectionProjection(
                section_id=section_id,
                status=_expected_section_status(
                    section_id,
                    facts,
                    coverage_by_section[section_id],
                ),
                facts=publishable,
            )
        )
        for fact in publishable:
            if fact.classification == "analysis_inference":
                continue
            primary_candidates.append(
                ReportPrimaryFactCandidate(
                    fact_id=fact.fact_id,
                    section_id=section_id,
                    subject=fact.subject,
                    statement=fact.statement,
                    classification=fact.classification,
                    distinct_source_count=len(
                        {reference.source_id for reference in fact.source_references}
                    ),
                    limitation=fact.limitation,
                )
            )
    if not 1 <= ordinary_fact_count <= 43 or not primary_candidates:
        _fail_projection()
    return ReportProjectionInventory(
        sections=tuple(sections),
        primary_candidates=tuple(primary_candidates),
    )


def project_report_fact_selection(
    inventory: ReportProjectionInventory,
    selection: ReportFactSelectionPlan,
    section_contract: tuple[ReportSectionDefinition, ...],
) -> ReportSynthesisContent:
    """Validate primary membership and construct every public report section."""

    if tuple(definition.section_id for definition in section_contract) != (
        "executive_summary",
        *CONTENT_SECTION_IDS,
    ):
        _fail_projection()
    if tuple(section.section_id for section in inventory.sections) != (
        CONTENT_SECTION_IDS
    ):
        _fail_projection()
    primary_ids = selection.primary_fact_ids
    if not 1 <= len(primary_ids) <= 5:
        _fail_projection()
    if len(primary_ids) != len(set(primary_ids)):
        _fail_projection()
    eligible_ids = {candidate.fact_id for candidate in inventory.primary_candidates}
    if any(fact_id not in eligible_ids for fact_id in primary_ids):
        _fail_projection()
    primary_membership = set(primary_ids)

    titles = {
        definition.section_id: definition.title for definition in section_contract
    }
    ordinary_sections: list[ReportSectionDraft] = []
    ordinary_primary_claims: list[ClaimDraft] = []
    ordinary_claim_count = 0
    for section in inventory.sections:
        projected_claims: list[ClaimDraft] = []
        for ordinal, fact in enumerate(section.facts, start=1):
            ordinary_claim_count += 1
            projected = ClaimDraft(
                title=f"{titles[section.section_id]} finding {ordinal}",
                statement=fact.statement,
                classification=fact.classification,
                fact_ids=(fact.fact_id,),
                importance=(
                    "primary" if fact.fact_id in primary_membership else "supporting"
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

    if not 1 <= ordinary_claim_count <= 43:
        _fail_projection()
    if len(ordinary_primary_claims) != len(primary_ids):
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
