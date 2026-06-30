from pathlib import Path

from game_market_intel.analysis import (
    analyze_opportunities_and_risks,
    analyze_player_feedback,
    analyze_recommendation_candidates,
    build_executive_snapshot,
)
from game_market_intel.ingestion import load_sample_inputs, normalize_inputs
from game_market_intel.models import OpportunityRiskItem, RecommendationCandidate

SAMPLE_DIR = Path(__file__).resolve().parents[2] / "data" / "sample"

FORBIDDEN_SNAPSHOT_WORDING = (
    "should launch",
    "recommended GTM plan",
    "market size",
    "guaranteed recommendation",
    "proven market opportunity",
    "revenue forecasting",
)


def _sample_inputs() -> tuple[
    tuple[OpportunityRiskItem, ...], tuple[RecommendationCandidate, ...]
]:
    project = normalize_inputs(*load_sample_inputs(SAMPLE_DIR))
    themes = analyze_player_feedback(project.player_feedback)
    opportunities_and_risks = analyze_opportunities_and_risks(project, themes)
    recommendation_candidates = analyze_recommendation_candidates(
        project, opportunities_and_risks
    )
    return opportunities_and_risks, recommendation_candidates


def test_executive_snapshot_derives_primary_signals_from_validated_outputs() -> None:
    opportunities_and_risks, recommendation_candidates = _sample_inputs()

    snapshot = build_executive_snapshot(
        opportunities_and_risks, recommendation_candidates
    )

    assert snapshot.classification == "analysis/inference"
    assert [item.item_type for item in snapshot.items] == [
        "opportunity_signal",
        "risk_signal",
        "recommendation_candidate_signal",
    ]
    assert [item.label for item in snapshot.items] == [
        "Combat feel as a replayability signal",
        "Upgrade clarity friction",
        "Investigate run variety and repetition tolerance further",
    ]
    assert "3 snapshot items cite resolved normalized evidence IDs" in (
        snapshot.coverage_note
    )
    assert all(item.evidence_ids for item in snapshot.items)


def test_executive_snapshot_prefers_research_followup_candidate() -> None:
    first = RecommendationCandidate(
        title="First product candidate",
        recommendation_type="product_focus_candidate",
        rationale="Supported signal for further validation.",
        caveat="Bounded input set only.",
        supporting_evidence_ids=("fb-ba08e6b46b18",),
        derived_from=("opportunity: First",),
    )
    research = RecommendationCandidate(
        title="Preferred research follow-up",
        recommendation_type="research_followup_candidate",
        rationale="Supported follow-up candidate for further validation.",
        caveat="Bounded input set only.",
        supporting_evidence_ids=("cmp-bf1fe3c8c0bb", "fb-ba08e6b46b18"),
        derived_from=("risk: Research",),
    )

    snapshot = build_executive_snapshot((), (first, research))

    assert len(snapshot.items) == 1
    assert snapshot.items[0].item_type == "recommendation_candidate_signal"
    assert snapshot.items[0].label == "Preferred research follow-up"
    assert snapshot.items[0].evidence_ids == (
        "cmp-bf1fe3c8c0bb",
        "fb-ba08e6b46b18",
    )


def test_executive_snapshot_returns_no_snapshot_note_when_no_signals_exist() -> None:
    snapshot = build_executive_snapshot((), ())

    assert snapshot.items == ()
    assert snapshot.coverage_note == (
        "No executive snapshot items were generated because no supported "
        "opportunities, risks, or recommendation candidates were available from "
        "the bounded input set."
    )


def test_executive_snapshot_preserves_evidence_order_and_bounded_wording() -> None:
    opportunities_and_risks, recommendation_candidates = _sample_inputs()
    snapshot = build_executive_snapshot(
        opportunities_and_risks, recommendation_candidates
    )
    opportunity = opportunities_and_risks[0]
    risk = next(
        finding for finding in opportunities_and_risks if finding.kind == "risk"
    )
    research = next(
        candidate
        for candidate in recommendation_candidates
        if candidate.recommendation_type == "research_followup_candidate"
    )
    snapshot_text = "\n".join(
        "\n".join((item.label, item.summary)) for item in snapshot.items
    )

    assert snapshot.items[0].evidence_ids == opportunity.evidence_ids
    assert snapshot.items[1].evidence_ids == risk.evidence_ids
    assert snapshot.items[2].evidence_ids == research.supporting_evidence_ids
    assert "bounded input set" in snapshot_text
    assert "further validation" in snapshot_text
    for forbidden in FORBIDDEN_SNAPSHOT_WORDING:
        assert forbidden not in snapshot_text
