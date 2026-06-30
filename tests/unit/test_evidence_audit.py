from pathlib import Path

from game_market_intel.analysis import (
    analyze_opportunities_and_risks,
    analyze_player_feedback,
    analyze_recommendation_candidates,
    build_evidence_citation_audit,
    build_executive_snapshot,
)
from game_market_intel.ingestion import load_sample_inputs, normalize_inputs
from game_market_intel.llm import MockCompetitorSummaryProvider

SAMPLE_DIR = Path(__file__).resolve().parents[2] / "data" / "sample"


def test_evidence_citation_audit_maps_outputs_to_resolved_ids() -> None:
    project = normalize_inputs(*load_sample_inputs(SAMPLE_DIR))
    summary = MockCompetitorSummaryProvider().summarize(project)
    themes = analyze_player_feedback(project.player_feedback)
    opportunities_and_risks = analyze_opportunities_and_risks(project, themes)
    recommendation_candidates = analyze_recommendation_candidates(
        project, opportunities_and_risks
    )
    executive_snapshot = build_executive_snapshot(
        opportunities_and_risks, recommendation_candidates
    )
    available_ids = {item.evidence_id for item in project.competitors} | {
        item.evidence_id for item in project.player_feedback
    }

    rows = build_evidence_citation_audit(
        project,
        summary,
        themes,
        opportunities_and_risks,
        recommendation_candidates,
        executive_snapshot,
    )
    row_keys = {(row.analysis_output, row.item) for row in rows}
    cited_ids = {evidence_id for row in rows for evidence_id in row.evidence_ids}

    assert rows == build_evidence_citation_audit(
        project,
        summary,
        themes,
        opportunities_and_risks,
        recommendation_candidates,
        executive_snapshot,
    )
    assert cited_ids <= available_ids
    assert ("Competitor matrix row", "Dead Cells") in row_keys
    assert any(row.analysis_output == "Competitor summary claim" for row in rows)
    assert any(row.analysis_output == "Player-feedback theme" for row in rows)
    assert any(row.analysis_output == "Opportunity finding" for row in rows)
    assert any(row.analysis_output == "Risk finding" for row in rows)
    assert any(row.analysis_output == "Recommendation candidate" for row in rows)
    assert any(row.analysis_output == "Executive snapshot" for row in rows)
    candidate_rows = [
        row for row in rows if row.analysis_output == "Recommendation candidate"
    ]
    snapshot_rows = [row for row in rows if row.analysis_output == "Executive snapshot"]
    assert len(candidate_rows) == len(recommendation_candidates)
    assert len(snapshot_rows) == len(executive_snapshot.items)
    assert any(
        row.evidence_scope == "player-feedback evidence" for row in candidate_rows
    )
    assert any(
        row.evidence_scope == "competitor + player-feedback evidence"
        for row in candidate_rows
    )
    assert all(row.evidence_ids for row in rows)
    assert any(
        row.evidence_scope == "competitor + player-feedback evidence" for row in rows
    )
    assert any(
        row.item.startswith("Primary opportunity signal:") for row in snapshot_rows
    )
    assert any(row.item.startswith("Primary risk signal:") for row in snapshot_rows)
    assert any(
        row.item.startswith("Candidate follow-up signal:") for row in snapshot_rows
    )
