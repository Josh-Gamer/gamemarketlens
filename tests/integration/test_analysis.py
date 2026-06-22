from game_market_intel.services.analysis import run_sample_analysis


def test_sample_analysis_produces_cited_markdown() -> None:
    result = run_sample_analysis()

    available_ids = {item.evidence_id for item in result.project.competitors}
    cited_ids = {
        evidence_id
        for claim in result.summary.claims
        for evidence_id in claim.evidence_ids
    }

    assert result.project.game.name == "Hades"
    assert result.summary.provider == "mock"
    assert cited_ids
    assert cited_ids <= available_ids
    assert all(f"[{evidence_id}]" in result.markdown for evidence_id in cited_ids)
    assert "Player feedback is normalized but not analyzed" in result.markdown
    assert "no live research was performed" in result.markdown
