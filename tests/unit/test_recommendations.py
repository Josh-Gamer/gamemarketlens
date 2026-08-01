from pathlib import Path

from game_market_intel.analysis import (
    analyze_opportunities_and_risks,
    analyze_player_feedback,
    analyze_recommendation_candidates,
)
from game_market_intel.ingestion import load_sample_inputs, normalize_inputs
from game_market_intel.models import (
    NormalizedProject,
    OpportunityRiskItem,
    RecommendationCandidate,
)

SAMPLE_DIR = Path(__file__).resolve().parents[2] / "data" / "sample"
VALID_TYPES = {
    "positioning_candidate",
    "product_focus_candidate",
    "risk_mitigation_candidate",
    "research_followup_candidate",
}
FORBIDDEN_CANDIDATE_WORDING = (
    "recommended strategy",
    "go-to-market",
    "GTM",
    "localization",
    "market sizing",
    "market demand",
    "players want",
    "the market shows",
    "guaranteed",
    "proves",
    "representative",
    "should launch",
    "revenue",
    "sales",
    "ROI",
    "CAC",
    "LTV",
    "wishlist",
    "review count",
)


def _sample_candidates() -> tuple[
    NormalizedProject,
    tuple[OpportunityRiskItem, ...],
    tuple[RecommendationCandidate, ...],
]:
    project = normalize_inputs(*load_sample_inputs(SAMPLE_DIR))
    themes = analyze_player_feedback(project.player_feedback)
    opportunities_and_risks = analyze_opportunities_and_risks(project, themes)
    candidates = analyze_recommendation_candidates(project, opportunities_and_risks)
    return project, opportunities_and_risks, candidates


def test_recommendation_candidates_are_deterministic_cited_and_typed() -> None:
    project, opportunities_and_risks, first = _sample_candidates()
    second = analyze_recommendation_candidates(project, opportunities_and_risks)
    available_ids = {item.evidence_id for item in project.competitors} | {
        item.evidence_id for item in project.player_feedback
    }
    cited_ids = {
        evidence_id
        for candidate in first
        for evidence_id in candidate.supporting_evidence_ids
    }

    assert first == second
    assert [candidate.title for candidate in first] == [
        "Use combat feel and build variety as a product focus candidate",
        "Frame narrative progress as a replay motivation candidate",
        "Validate upgrade clarity as an onboarding risk mitigation candidate",
        "Investigate run variety and repetition tolerance further",
    ]
    assert [candidate.recommendation_type for candidate in first] == [
        "product_focus_candidate",
        "positioning_candidate",
        "risk_mitigation_candidate",
        "research_followup_candidate",
    ]
    assert cited_ids
    assert cited_ids <= available_ids
    assert all(evidence_id.startswith(("cmp-", "fb-")) for evidence_id in cited_ids)
    for candidate in first:
        assert candidate.classification == "analysis/inference"
        assert candidate.recommendation_type in VALID_TYPES
        assert candidate.rationale
        assert candidate.caveat
        assert candidate.supporting_evidence_ids
        assert candidate.derived_from


def test_recommendation_candidates_are_not_generated_from_context_alone() -> None:
    project = normalize_inputs(*load_sample_inputs(SAMPLE_DIR))

    assert analyze_recommendation_candidates(project, ()) == ()


def test_recommendation_candidate_wording_stays_bounded() -> None:
    _, _, candidates = _sample_candidates()
    candidate_text = "\n".join(
        "\n".join((candidate.title, candidate.rationale, candidate.caveat))
        for candidate in candidates
    )

    for forbidden in FORBIDDEN_CANDIDATE_WORDING:
        assert forbidden not in candidate_text
