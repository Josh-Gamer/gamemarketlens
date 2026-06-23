import json

from pytest import MonkeyPatch, raises

from game_market_intel.config import AppSettings
from game_market_intel.models import (
    CompetitorSummary,
    NormalizedProject,
    SummaryClaim,
)
from game_market_intel.services.analysis import (
    AnalysisPipelineError,
    run_sample_analysis,
)


class _OpenAIStubProvider:
    def summarize(self, project: NormalizedProject) -> CompetitorSummary:
        competitor = project.competitors[0]
        return CompetitorSummary(
            overview="A bounded fake-client integration summary.",
            claims=(
                SummaryClaim(
                    text="The summary cites a supplied competitor.",
                    evidence_ids=(competitor.evidence_id,),
                ),
            ),
            provider="openai",
            model="unit-test-model",
            prompt_version="openai-competitor-summary-v1",
        )


def test_sample_analysis_produces_cited_offline_exports(
    monkeypatch: MonkeyPatch,
) -> None:
    monkeypatch.setenv("GMI_PROVIDER", "mock")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_MODEL", raising=False)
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
    assert exported["schema_version"] == "2b.1"
    assert exported["normalized_inputs"] == result.project.model_dump(mode="json")
    assert exported["competitor_summary"] == result.summary.model_dump(mode="json")
    assert exported["player_feedback_themes"] == [
        theme.model_dump(mode="json") for theme in result.player_feedback_themes
    ]
    assert exported["provider_metadata"]["mode"] == "offline"
    assert exported["markdown"] == result.markdown


def test_sample_analysis_supports_openai_metadata_without_network() -> None:
    result = run_sample_analysis(provider=_OpenAIStubProvider())
    exported = json.loads(result.json_export)

    assert result.summary.provider == "openai"
    assert "OpenAI cited competitor summary" in result.markdown
    assert "configured OpenAI provider" in result.markdown
    assert "no live research or external API call was performed" not in result.markdown
    assert exported["schema_version"] == "2b.1"
    assert exported["provider_metadata"] == {
        "provider": "openai",
        "model": "unit-test-model",
        "prompt_version": "openai-competitor-summary-v1",
        "mode": "online",
    }


def test_explicit_openai_selection_without_key_is_actionable() -> None:
    settings = AppSettings(
        provider="openai",
        openai_api_key=None,
        openai_model="unit-test-model",
    )

    with raises(AnalysisPipelineError, match="OPENAI_API_KEY"):
        run_sample_analysis(settings=settings)
