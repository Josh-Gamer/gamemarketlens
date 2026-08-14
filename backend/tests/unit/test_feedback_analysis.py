from pathlib import Path

from game_market_intel.analysis import analyze_player_feedback
from game_market_intel.ingestion import load_sample_inputs, normalize_inputs

SAMPLE_DIR = Path(__file__).resolve().parents[2] / "data" / "sample"


def test_feedback_analysis_is_deterministic_and_cited() -> None:
    project = normalize_inputs(*load_sample_inputs(SAMPLE_DIR))

    first = analyze_player_feedback(project.player_feedback)
    second = analyze_player_feedback(project.player_feedback)

    available_ids = {item.evidence_id for item in project.player_feedback}
    cited_ids = {evidence_id for theme in first for evidence_id in theme.evidence_ids}

    assert first == second
    assert [theme.title for theme in first] == [
        "Combat feel and build variety",
        "Narrative as run-to-run motivation",
        "Upgrade onboarding clarity",
        "Room repetition",
    ]
    assert cited_ids
    assert cited_ids <= available_ids
    assert all(evidence_id.startswith("fb-") for evidence_id in cited_ids)
    assert all(theme.classification == "analysis_inference" for theme in first)
