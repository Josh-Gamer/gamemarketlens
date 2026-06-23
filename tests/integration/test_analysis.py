import json

from game_market_intel.services.analysis import run_sample_analysis


def test_sample_analysis_produces_cited_offline_exports() -> None:
    result = run_sample_analysis()

    competitor_ids = {item.evidence_id for item in result.project.competitors}
    cited_competitor_ids = {
        evidence_id
        for claim in result.summary.claims
        for evidence_id in claim.evidence_ids
    }
    feedback_ids = {item.evidence_id for item in result.project.player_feedback}
    cited_feedback_ids = {
        evidence_id
        for theme in result.player_feedback_themes
        for evidence_id in theme.evidence_ids
    }
    exported = json.loads(result.json_export)

    assert result.project.game.name == "Hades"
    assert result.summary.provider == "mock"
    assert cited_competitor_ids
    assert cited_competitor_ids <= competitor_ids
    assert cited_feedback_ids
    assert cited_feedback_ids <= feedback_ids
    assert all(item.startswith("fb-") for item in cited_feedback_ids)
    assert all(
        f"[{evidence_id}]" in result.markdown
        for evidence_id in cited_competitor_ids | cited_feedback_ids
    )
    assert "Player feedback themes (analysis/inference)" in result.markdown
    assert "not directly observed facts" in result.markdown
    assert "no live research or external API call was performed" in result.markdown
    assert exported["schema_version"] == "2a.1"
    assert exported["normalized_inputs"] == result.project.model_dump(mode="json")
    assert exported["competitor_summary"] == result.summary.model_dump(mode="json")
    assert exported["player_feedback_themes"] == [
        theme.model_dump(mode="json") for theme in result.player_feedback_themes
    ]
    assert exported["provider_metadata"]["mode"] == "offline"
    assert exported["markdown"] == result.markdown
