from pathlib import Path

from game_market_intel.analysis import (
    analyze_opportunities_and_risks,
    analyze_player_feedback,
)
from game_market_intel.ingestion import load_sample_inputs, normalize_inputs
from game_market_intel.models import PlayerFeedbackTheme

SAMPLE_DIR = Path(__file__).resolve().parents[2] / "data" / "sample"


def test_opportunity_risk_analysis_is_deterministic_and_cited() -> None:
    project = normalize_inputs(*load_sample_inputs(SAMPLE_DIR))
    themes = analyze_player_feedback(project.player_feedback)

    first = analyze_opportunities_and_risks(project, themes)
    second = analyze_opportunities_and_risks(project, themes)

    available_ids = {item.evidence_id for item in project.competitors} | {
        item.evidence_id for item in project.player_feedback
    }
    cited_ids = {
        evidence_id for finding in first for evidence_id in finding.evidence_ids
    }

    assert first == second
    assert [(finding.kind, finding.title) for finding in first] == [
        ("opportunity", "Combat feel as a replayability signal"),
        ("opportunity", "Narrative progress as a run-motivation signal"),
        ("risk", "Upgrade clarity friction"),
        ("risk", "Room repetition fatigue"),
    ]
    assert cited_ids
    assert cited_ids <= available_ids
    assert all(evidence_id.startswith(("cmp-", "fb-")) for evidence_id in cited_ids)
    assert all(finding.classification == "analysis_inference" for finding in first)
    assert any(evidence_id.startswith("cmp-") for evidence_id in first[0].evidence_ids)
    assert any(evidence_id.startswith("fb-") for evidence_id in first[0].evidence_ids)


def test_opportunity_risk_analysis_returns_empty_for_unsupported_theme() -> None:
    project = normalize_inputs(*load_sample_inputs(SAMPLE_DIR))
    unsupported_theme = PlayerFeedbackTheme(
        title="Visual style response",
        sentiment="mixed",
        analysis="This theme has evidence but no Phase 2E opportunity/risk rule.",
        evidence_ids=(project.player_feedback[0].evidence_id,),
    )

    assert analyze_opportunities_and_risks(project, (unsupported_theme,)) == ()
