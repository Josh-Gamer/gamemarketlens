"""Deterministic recommendation-candidate analysis over validated findings."""

from dataclasses import dataclass
from typing import Literal

from game_market_intel.models import (
    NormalizedProject,
    OpportunityRiskItem,
    RecommendationCandidate,
)

RECOMMENDATION_CANDIDATE_ANALYZER_VERSION = (
    "deterministic-recommendation-candidate-rules-v1"
)


@dataclass(frozen=True)
class _RecommendationRule:
    source_kind: Literal["opportunity", "risk"]
    source_title: str
    title: str
    recommendation_type: Literal[
        "positioning_candidate",
        "product_focus_candidate",
        "risk_mitigation_candidate",
        "research_followup_candidate",
    ]
    rationale: str
    caveat: str


_RECOMMENDATION_RULES = (
    _RecommendationRule(
        source_kind="opportunity",
        source_title="Combat feel as a replayability signal",
        title="Use combat feel and build variety as a product focus candidate",
        recommendation_type="product_focus_candidate",
        rationale=(
            "Supplied feedback links responsive combat and weapon experimentation "
            "with repeat-run interest, while supplied competitor evidence "
            "foregrounds combat, weapons, or run variation. This makes combat "
            "feel and build variety a supported signal for further product "
            "focus."
        ),
        caveat=(
            "This candidate comes from bounded supplied evidence and needs "
            "further validation before any product decision."
        ),
    ),
    _RecommendationRule(
        source_kind="opportunity",
        source_title="Narrative progress as a run-motivation signal",
        title="Frame narrative progress as a replay motivation candidate",
        recommendation_type="positioning_candidate",
        rationale=(
            "Supplied feedback connects changing conversations and story "
            "progress with motivation across repeated runs. This makes "
            "narrative progress a supported signal for a bounded positioning "
            "candidate."
        ),
        caveat=(
            "This candidate is based on a small supplied input set and should be "
            "validated with additional research before use."
        ),
    ),
    _RecommendationRule(
        source_kind="risk",
        source_title="Upgrade clarity friction",
        title="Validate upgrade clarity as an onboarding risk mitigation candidate",
        recommendation_type="risk_mitigation_candidate",
        rationale=(
            "Supplied feedback identifies difficulty understanding upgrade "
            "choices during early runs. This makes upgrade clarity a supported "
            "risk signal for mitigation exploration."
        ),
        caveat=(
            "This candidate identifies a supported risk signal; it is not a "
            "designed tutorial solution or product mandate."
        ),
    ),
    _RecommendationRule(
        source_kind="risk",
        source_title="Room repetition fatigue",
        title="Investigate run variety and repetition tolerance further",
        recommendation_type="research_followup_candidate",
        rationale=(
            "Supplied feedback describes room familiarity as repetition, while "
            "supplied competitor evidence includes route or run variation. This "
            "makes run variety and repetition tolerance a supported follow-up "
            "research candidate."
        ),
        caveat=(
            "This candidate suggests a follow-up question for the bounded input; "
            "it is not a broad audience measurement."
        ),
    ),
)


def analyze_recommendation_candidates(
    project: NormalizedProject,
    opportunities_and_risks: tuple[OpportunityRiskItem, ...],
) -> tuple[RecommendationCandidate, ...]:
    """Derive bounded recommendation candidates without provider calls.

    Project context is available for future wording, but a candidate is emitted
    only from an existing opportunity/risk finding with supporting evidence.
    """

    del project
    findings_by_key = {
        (finding.kind, finding.title): finding for finding in opportunities_and_risks
    }

    candidates: list[RecommendationCandidate] = []
    for rule in _RECOMMENDATION_RULES:
        finding = findings_by_key.get((rule.source_kind, rule.source_title))
        if finding is None:
            continue

        candidates.append(
            RecommendationCandidate(
                title=rule.title,
                recommendation_type=rule.recommendation_type,
                rationale=rule.rationale,
                caveat=rule.caveat,
                supporting_evidence_ids=finding.evidence_ids,
                derived_from=(f"{finding.kind}: {finding.title}",),
            )
        )

    return tuple(candidates)
