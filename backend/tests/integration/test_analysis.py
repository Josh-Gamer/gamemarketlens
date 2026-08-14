import json
import re
from pathlib import Path
from typing import Any

from pytest import MonkeyPatch, raises

from game_market_intel.config import AppSettings
from game_market_intel.llm import (
    MockCompetitorSummaryProvider,
    ProviderExecutionError,
)
from game_market_intel.models import (
    AnalysisResult,
    CompetitorSummary,
    ExecutiveSnapshot,
    ExecutiveSnapshotItem,
    NormalizedPlayerFeedback,
    NormalizedProject,
    OpportunityRiskItem,
    PlayerFeedbackTheme,
    RecommendationCandidate,
    SummaryClaim,
)
from game_market_intel.services.analysis import (
    AnalysisPipelineError,
    run_custom_analysis,
    run_sample_analysis,
)

SAMPLE_DIR = Path(__file__).resolve().parents[2] / "data" / "sample"


class _OpenAIStubProvider:
    def __init__(self) -> None:
        self.calls = 0

    def summarize(self, project: NormalizedProject) -> CompetitorSummary:
        self.calls += 1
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


def _assert_competitor_matrix_resolves(result: AnalysisResult) -> None:
    project = result.project
    markdown = result.markdown
    matrix_start = markdown.index("## Competitor comparison matrix")
    summary_headings = (
        "## Mock cited competitor summary",
        "## OpenAI cited competitor summary",
    )
    summary_start = min(
        markdown.index(heading) for heading in summary_headings if heading in markdown
    )
    matrix_section = markdown[matrix_start:summary_start]

    assert matrix_start < summary_start
    for competitor in project.competitors:
        assert competitor.name in matrix_section
        assert competitor.genre in matrix_section
        assert ", ".join(competitor.platforms) in matrix_section
        assert competitor.positioning in matrix_section
        assert ", ".join(competitor.differentiators) in matrix_section
        assert f"[{competitor.evidence_id}]" in matrix_section
        assert f"#### [{competitor.evidence_id}]" in markdown


def _assert_evidence_audit_resolves(result: AnalysisResult) -> None:
    project = result.project
    markdown = result.markdown
    audit_start = markdown.index("## Evidence audit / citation coverage map")
    source_register_start = markdown.index("## Source register")
    audit_section = markdown[audit_start:source_register_start]
    available_ids = {item.evidence_id for item in project.competitors} | {
        item.evidence_id for item in project.player_feedback
    }
    cited_ids = set(
        re.findall(r"\[(cmp-[0-9a-f]{12}|fb-[0-9a-f]{12})\]", audit_section)
    )

    assert audit_start < source_register_start
    assert cited_ids
    assert cited_ids <= available_ids
    assert "Competitor matrix row" in audit_section
    assert "Competitor summary claim" in audit_section
    assert "Player-feedback theme" in audit_section
    assert "Opportunity finding" in audit_section
    assert "Risk finding" in audit_section
    assert "Recommendation candidate" in audit_section
    assert "Executive snapshot" in audit_section


def _assert_exported_evidence_audit_resolves(
    result: AnalysisResult, exported: dict[str, Any]
) -> None:
    available_ids = {item.evidence_id for item in result.project.competitors} | {
        item.evidence_id for item in result.project.player_feedback
    }
    rows = exported["evidence_audit"]
    assert isinstance(rows, list)
    assert rows

    output_groups = {row["analysis_output"] for row in rows}
    assert {
        "Competitor matrix row",
        "Competitor summary claim",
        "Player-feedback theme",
        "Opportunity finding",
        "Risk finding",
        "Recommendation candidate",
        "Executive snapshot",
    } <= output_groups
    assert "Analysis trace" not in output_groups
    assert "Source register" not in output_groups

    for row in rows:
        assert set(row) == {
            "analysis_output",
            "item",
            "evidence_scope",
            "resolved_evidence_ids",
        }
        resolved_ids = row["resolved_evidence_ids"]
        assert isinstance(resolved_ids, list)
        assert resolved_ids
        assert set(resolved_ids) <= available_ids
        assert all(
            re.fullmatch(r"(cmp|fb)-[0-9a-f]{12}", evidence_id)
            for evidence_id in resolved_ids
        )


def _assert_source_register_resolves(
    result: AnalysisResult, exported: dict[str, Any]
) -> None:
    available_ids = {item.evidence_id for item in result.project.competitors} | {
        item.evidence_id for item in result.project.player_feedback
    }
    rows = exported["source_register"]
    markdown = result.markdown
    source_start = markdown.index("## Source register")
    register_start = markdown.index("## Evidence register")
    source_section = markdown[source_start:register_start]

    assert source_start < register_start
    assert "derived from supplied source metadata" in source_section
    assert "not source credibility scoring" in source_section
    assert rows == [row.model_dump(mode="json") for row in result.source_register]
    assert rows
    for row in rows:
        assert set(row) == {
            "source_label",
            "source_type",
            "source_url",
            "evidence_scope",
            "evidence_ids",
        }
        evidence_ids = row["evidence_ids"]
        assert isinstance(evidence_ids, list)
        assert evidence_ids
        assert set(evidence_ids) <= available_ids
        for evidence_id in evidence_ids:
            assert re.fullmatch(r"(cmp|fb)-[0-9a-f]{12}", evidence_id)
            assert f"[{evidence_id}]" in source_section


def _assert_exported_analysis_trace(
    result: AnalysisResult, exported: dict[str, Any]
) -> None:
    trace = exported["analysis_trace"]
    assert trace == {
        "generated_at": exported["generated_at"],
        "provider": result.summary.provider,
        "model": result.summary.model,
        "prompt_version": result.summary.prompt_version,
        "feedback_analyzer_version": "deterministic-keyword-rules-v1",
        "opportunity_risk_analyzer_version": (
            "deterministic-opportunity-risk-rules-v1"
        ),
        "recommendation_candidate_analyzer_version": (
            "deterministic-recommendation-candidate-rules-v1"
        ),
        "executive_snapshot_analyzer_version": "deterministic-executive-snapshot-v1",
    }


def _assert_recommendation_candidates_resolve(result: AnalysisResult) -> None:
    project = result.project
    markdown = result.markdown
    candidate_start = markdown.index(
        "## Recommendation candidates (analysis/inference)"
    )
    audit_start = markdown.index("## Evidence audit / citation coverage map")
    candidate_section = markdown[candidate_start:audit_start]
    available_ids = {item.evidence_id for item in project.competitors} | {
        item.evidence_id for item in project.player_feedback
    }

    assert candidate_start < audit_start
    assert "not GTM strategy, localization advice, market sizing" in (candidate_section)
    assert result.recommendation_candidates
    for candidate in result.recommendation_candidates:
        assert candidate.classification == "analysis/inference"
        assert candidate.recommendation_type.endswith("_candidate")
        assert candidate.rationale
        assert candidate.caveat
        assert candidate.derived_from
        assert candidate.supporting_evidence_ids
        assert set(candidate.supporting_evidence_ids) <= available_ids
        assert f"Candidate: {candidate.title}" in candidate_section
        for evidence_id in candidate.supporting_evidence_ids:
            assert f"[{evidence_id}]" in candidate_section


def _assert_executive_snapshot_resolves(result: AnalysisResult) -> None:
    project = result.project
    markdown = result.markdown
    scope_start = markdown.index("## Scope and limitations")
    snapshot_start = markdown.index("## Executive snapshot (analysis/inference)")
    matrix_start = markdown.index("## Competitor comparison matrix")
    snapshot_section = markdown[snapshot_start:matrix_start]
    available_ids = {item.evidence_id for item in project.competitors} | {
        item.evidence_id for item in project.player_feedback
    }
    labels = {
        "opportunity_signal": "Primary opportunity signal",
        "risk_signal": "Primary risk signal",
        "recommendation_candidate_signal": "Candidate follow-up signal",
    }

    assert scope_start < snapshot_start < matrix_start
    assert result.executive_snapshot.classification == "analysis/inference"
    assert result.executive_snapshot.items
    assert "deterministically derived from already validated analysis outputs" in (
        snapshot_section
    )
    assert "not GTM strategy, localization advice, market sizing" in snapshot_section
    assert "should launch" not in snapshot_section
    for item in result.executive_snapshot.items:
        assert item.evidence_ids
        assert set(item.evidence_ids) <= available_ids
        assert f"{labels[item.item_type]}: {item.label}" in snapshot_section
        for evidence_id in item.evidence_ids:
            assert f"[{evidence_id}]" in snapshot_section


def test_sample_analysis_produces_cited_offline_exports(
    monkeypatch: MonkeyPatch,
) -> None:
    monkeypatch.setenv("GMI_PROVIDER", "mock")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_MODEL", raising=False)
    result = run_sample_analysis()

    competitor_ids = {item.evidence_id for item in result.project.competitors}
    feedback_ids = {item.evidence_id for item in result.project.player_feedback}
    available_ids = competitor_ids | feedback_ids
    cited_competitor_ids = {
        evidence_id
        for claim in result.summary.claims
        for evidence_id in claim.evidence_ids
    }
    cited_feedback_ids = {
        evidence_id
        for theme in result.player_feedback_themes
        for evidence_id in theme.evidence_ids
    }
    cited_opportunity_risk_ids = {
        evidence_id
        for finding in result.opportunities_and_risks
        for evidence_id in finding.evidence_ids
    }
    cited_candidate_ids = {
        evidence_id
        for candidate in result.recommendation_candidates
        for evidence_id in candidate.supporting_evidence_ids
    }
    cited_snapshot_ids = {
        evidence_id
        for item in result.executive_snapshot.items
        for evidence_id in item.evidence_ids
    }
    exported = json.loads(result.json_export)

    assert result.project.game.name == "Hades"
    assert result.summary.provider == "mock"
    assert cited_competitor_ids
    assert cited_competitor_ids <= competitor_ids
    assert cited_feedback_ids
    assert cited_feedback_ids <= feedback_ids
    assert cited_opportunity_risk_ids
    assert cited_opportunity_risk_ids <= available_ids
    assert cited_candidate_ids
    assert cited_candidate_ids <= available_ids
    assert cited_snapshot_ids
    assert cited_snapshot_ids <= available_ids
    assert all(item.startswith("fb-") for item in cited_feedback_ids)
    assert all(
        f"[{evidence_id}]" in result.markdown
        for evidence_id in (
            cited_competitor_ids
            | cited_feedback_ids
            | cited_opportunity_risk_ids
            | cited_candidate_ids
            | cited_snapshot_ids
        )
    )
    assert "Player feedback themes (analysis/inference)" in result.markdown
    assert "Opportunities and risks (analysis/inference)" in result.markdown
    assert "Recommendation candidates (analysis/inference)" in result.markdown
    assert "not directly observed facts" in result.markdown
    assert "not recommendations, market sizing, or GTM/localization advice" in (
        result.markdown
    )
    assert "no live research or external API call was performed" in result.markdown
    assert exported["schema_version"] == "3c.3"
    assert exported["normalized_inputs"] == result.project.model_dump(mode="json")
    _assert_competitor_matrix_resolves(result)
    _assert_evidence_audit_resolves(result)
    _assert_exported_evidence_audit_resolves(result, exported)
    _assert_source_register_resolves(result, exported)
    _assert_exported_analysis_trace(result, exported)
    _assert_recommendation_candidates_resolve(result)
    _assert_executive_snapshot_resolves(result)
    assert exported["competitor_summary"] == result.summary.model_dump(mode="json")
    assert exported["player_feedback_themes"] == [
        theme.model_dump(mode="json") for theme in result.player_feedback_themes
    ]
    assert exported["opportunities_and_risks"] == [
        finding.model_dump(mode="json") for finding in result.opportunities_and_risks
    ]
    assert exported["recommendation_candidates"] == [
        candidate.model_dump(mode="json")
        for candidate in result.recommendation_candidates
    ]
    assert exported["executive_snapshot"] == result.executive_snapshot.model_dump(
        mode="json"
    )
    assert exported["provider_metadata"]["mode"] == "offline"
    assert exported["markdown"] == result.markdown


def test_sample_analysis_supports_openai_metadata_without_network() -> None:
    provider = _OpenAIStubProvider()
    result = run_sample_analysis(provider=provider)
    mock_result = run_sample_analysis(provider=MockCompetitorSummaryProvider())
    exported = json.loads(result.json_export)

    assert result.summary.provider == "openai"
    assert provider.calls == 1
    assert "OpenAI cited competitor summary" in result.markdown
    assert "configured OpenAI provider" in result.markdown
    assert "no live research or external API call was performed" not in result.markdown
    _assert_competitor_matrix_resolves(result)
    _assert_evidence_audit_resolves(result)
    _assert_exported_evidence_audit_resolves(result, exported)
    _assert_source_register_resolves(result, exported)
    _assert_exported_analysis_trace(result, exported)
    _assert_recommendation_candidates_resolve(result)
    _assert_executive_snapshot_resolves(result)
    assert exported["schema_version"] == "3c.3"
    assert exported["opportunities_and_risks"] == [
        finding.model_dump(mode="json") for finding in result.opportunities_and_risks
    ]
    assert exported["recommendation_candidates"] == [
        candidate.model_dump(mode="json")
        for candidate in result.recommendation_candidates
    ]
    assert exported["executive_snapshot"] == result.executive_snapshot.model_dump(
        mode="json"
    )
    assert result.executive_snapshot == mock_result.executive_snapshot
    assert result.recommendation_candidates == mock_result.recommendation_candidates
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

    with raises(AnalysisPipelineError, match="OPENAI_API_KEY") as exc_info:
        run_sample_analysis(settings=settings)

    assert exc_info.value.kind == "provider_configuration"


def _custom_uploads() -> tuple[bytes, bytes]:
    return (
        (SAMPLE_DIR / "competitors.csv").read_bytes(),
        (SAMPLE_DIR / "player_feedback.txt").read_bytes(),
    )


class _UnknownCompetitorCitationProvider:
    def summarize(self, project: NormalizedProject) -> CompetitorSummary:
        return CompetitorSummary(
            overview="Invalid citation fixture.",
            claims=(
                SummaryClaim(
                    text="This claim cites evidence outside the project.",
                    evidence_ids=("cmp-unknown",),
                ),
            ),
            provider="mock",
            model="invalid-citation-fixture",
            prompt_version="invalid-citation-fixture-v1",
        )


def test_custom_analysis_reuses_offline_pipeline(
    monkeypatch: MonkeyPatch,
) -> None:
    monkeypatch.setenv("GMI_PROVIDER", "mock")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_MODEL", raising=False)
    competitor_csv, feedback_txt = _custom_uploads()

    result = run_custom_analysis(
        project_title="Custom Hades",
        competitor_csv=competitor_csv,
        competitor_filename="competitors.csv",
        feedback_txt=feedback_txt,
        feedback_filename="player_feedback.txt",
    )
    exported = json.loads(result.json_export)

    assert result.project.game.name == "Custom Hades"
    assert result.project.game.genre == "Not supplied by custom upload"
    assert result.project.game.business_question == "Not supplied by custom upload"
    assert result.summary.provider == "mock"
    assert len(result.project.competitors) == 2
    assert len(result.project.player_feedback) == 4
    assert len(result.player_feedback_themes) == 4
    assert len(result.opportunities_and_risks) == 4
    assert "Custom uploads are bounded" in result.markdown
    assert "## Project context (user-supplied)" in result.markdown
    assert "not observed market facts" in result.markdown
    assert "Not supplied by custom upload" in result.markdown
    _assert_competitor_matrix_resolves(result)
    _assert_evidence_audit_resolves(result)
    _assert_exported_evidence_audit_resolves(result, exported)
    _assert_source_register_resolves(result, exported)
    _assert_exported_analysis_trace(result, exported)
    _assert_recommendation_candidates_resolve(result)
    _assert_executive_snapshot_resolves(result)
    assert exported["schema_version"] == "3c.3"
    assert exported["normalized_inputs"] == result.project.model_dump(mode="json")
    assert exported["opportunities_and_risks"] == [
        finding.model_dump(mode="json") for finding in result.opportunities_and_risks
    ]
    assert exported["recommendation_candidates"] == [
        candidate.model_dump(mode="json")
        for candidate in result.recommendation_candidates
    ]
    assert exported["executive_snapshot"] == result.executive_snapshot.model_dump(
        mode="json"
    )
    assert exported["provider_metadata"]["mode"] == "offline"


def test_custom_analysis_renders_supplied_project_context(
    monkeypatch: MonkeyPatch,
) -> None:
    monkeypatch.setenv("GMI_PROVIDER", "mock")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_MODEL", raising=False)
    competitor_csv, feedback_txt = _custom_uploads()

    result = run_custom_analysis(
        project_title="Custom Hades",
        competitor_csv=competitor_csv,
        competitor_filename="competitors.csv",
        feedback_txt=feedback_txt,
        feedback_filename="player_feedback.txt",
        target_market="North America",
        platforms="PC; Nintendo Switch; PlayStation; Xbox",
        genre="Action roguelike",
        audience="Players interested in replayable combat and narrative progression",
        business_question=(
            "What positioning signals and risks should be considered for a "
            "premium roguelike launch?"
        ),
    )
    exported = json.loads(result.json_export)

    assert result.project.game.target_market == "North America"
    assert result.project.game.platforms == (
        "PC",
        "Nintendo Switch",
        "PlayStation",
        "Xbox",
    )
    assert result.project.game.genre == "Action roguelike"
    assert (
        result.project.game.audience
        == "Players interested in replayable combat and narrative progression"
    )
    assert result.project.game.business_question.startswith("What positioning signals")
    assert "## Project context (user-supplied)" in result.markdown
    assert "- Target market: North America" in result.markdown
    assert "- Platforms: PC, Nintendo Switch, PlayStation, Xbox" in result.markdown
    assert "not observed market facts" in result.markdown
    assert exported["schema_version"] == "3c.3"
    assert exported["normalized_inputs"]["game"] == result.project.game.model_dump(
        mode="json"
    )


def test_custom_analysis_rejects_unknown_competitor_citation() -> None:
    competitor_csv, feedback_txt = _custom_uploads()

    with raises(AnalysisPipelineError, match="cmp-unknown") as exc_info:
        run_custom_analysis(
            project_title="Custom Hades",
            competitor_csv=competitor_csv,
            competitor_filename="competitors.csv",
            feedback_txt=feedback_txt,
            feedback_filename="player_feedback.txt",
            provider=_UnknownCompetitorCitationProvider(),
        )

    assert exc_info.value.kind == "citation_validation"


def test_custom_analysis_rejects_unknown_feedback_citation(
    monkeypatch: MonkeyPatch,
) -> None:
    competitor_csv, feedback_txt = _custom_uploads()

    def invalid_feedback_analysis(
        feedback: tuple[NormalizedPlayerFeedback, ...],
    ) -> tuple[PlayerFeedbackTheme, ...]:
        return (
            PlayerFeedbackTheme(
                title="Invalid citation fixture",
                sentiment="mixed",
                analysis="This fixture must be rejected.",
                evidence_ids=("fb-000000000000",),
            ),
        )

    monkeypatch.setattr(
        "game_market_intel.services.analysis.analyze_player_feedback",
        invalid_feedback_analysis,
    )

    with raises(AnalysisPipelineError, match="fb-000000000000"):
        run_custom_analysis(
            project_title="Custom Hades",
            competitor_csv=competitor_csv,
            competitor_filename="competitors.csv",
            feedback_txt=feedback_txt,
            feedback_filename="player_feedback.txt",
            provider=MockCompetitorSummaryProvider(),
        )


def test_custom_analysis_rejects_unknown_opportunity_risk_citation(
    monkeypatch: MonkeyPatch,
) -> None:
    competitor_csv, feedback_txt = _custom_uploads()

    def invalid_opportunity_analysis(
        project: NormalizedProject,
        themes: tuple[PlayerFeedbackTheme, ...],
    ) -> tuple[OpportunityRiskItem, ...]:
        return (
            OpportunityRiskItem(
                kind="risk",
                title="Invalid citation fixture",
                analysis="This fixture must be rejected before rendering.",
                evidence_ids=("cmp-000000000000",),
            ),
        )

    monkeypatch.setattr(
        "game_market_intel.services.analysis.analyze_opportunities_and_risks",
        invalid_opportunity_analysis,
    )

    with raises(AnalysisPipelineError, match="cmp-000000000000"):
        run_custom_analysis(
            project_title="Custom Hades",
            competitor_csv=competitor_csv,
            competitor_filename="competitors.csv",
            feedback_txt=feedback_txt,
            feedback_filename="player_feedback.txt",
            provider=MockCompetitorSummaryProvider(),
        )


def test_custom_analysis_rejects_unknown_recommendation_candidate_citation(
    monkeypatch: MonkeyPatch,
) -> None:
    competitor_csv, feedback_txt = _custom_uploads()

    def invalid_recommendation_analysis(
        project: NormalizedProject,
        opportunities_and_risks: tuple[OpportunityRiskItem, ...],
    ) -> tuple[RecommendationCandidate, ...]:
        return (
            RecommendationCandidate(
                title="Invalid candidate fixture",
                recommendation_type="research_followup_candidate",
                rationale="This fixture must be rejected before rendering.",
                caveat="This fixture should not be displayed.",
                supporting_evidence_ids=("fb-000000000000",),
                derived_from=("risk: Invalid citation fixture",),
            ),
        )

    monkeypatch.setattr(
        "game_market_intel.services.analysis.analyze_recommendation_candidates",
        invalid_recommendation_analysis,
    )

    with raises(AnalysisPipelineError, match="fb-000000000000"):
        run_custom_analysis(
            project_title="Custom Hades",
            competitor_csv=competitor_csv,
            competitor_filename="competitors.csv",
            feedback_txt=feedback_txt,
            feedback_filename="player_feedback.txt",
            provider=MockCompetitorSummaryProvider(),
        )


def test_custom_analysis_rejects_unknown_executive_snapshot_citation(
    monkeypatch: MonkeyPatch,
) -> None:
    competitor_csv, feedback_txt = _custom_uploads()

    def invalid_executive_snapshot(
        opportunities_and_risks: tuple[OpportunityRiskItem, ...],
        recommendation_candidates: tuple[RecommendationCandidate, ...],
    ) -> ExecutiveSnapshot:
        return ExecutiveSnapshot(
            items=(
                ExecutiveSnapshotItem(
                    label="Invalid snapshot fixture",
                    item_type="recommendation_candidate_signal",
                    summary="This fixture must be rejected before rendering.",
                    evidence_ids=("fb-000000000000",),
                ),
            ),
            coverage_note="1 snapshot item cites resolved normalized evidence IDs.",
        )

    monkeypatch.setattr(
        "game_market_intel.services.analysis.build_executive_snapshot",
        invalid_executive_snapshot,
    )

    with raises(AnalysisPipelineError, match="fb-000000000000"):
        run_custom_analysis(
            project_title="Custom Hades",
            competitor_csv=competitor_csv,
            competitor_filename="competitors.csv",
            feedback_txt=feedback_txt,
            feedback_filename="player_feedback.txt",
            provider=MockCompetitorSummaryProvider(),
        )


def test_custom_analysis_allows_no_supported_opportunity_risk_findings(
    monkeypatch: MonkeyPatch,
) -> None:
    competitor_csv, feedback_txt = _custom_uploads()

    def no_supported_opportunity_analysis(
        project: NormalizedProject,
        themes: tuple[PlayerFeedbackTheme, ...],
    ) -> tuple[OpportunityRiskItem, ...]:
        return ()

    monkeypatch.setattr(
        "game_market_intel.services.analysis.analyze_opportunities_and_risks",
        no_supported_opportunity_analysis,
    )

    result = run_custom_analysis(
        project_title="Custom Hades",
        competitor_csv=competitor_csv,
        competitor_filename="competitors.csv",
        feedback_txt=feedback_txt,
        feedback_filename="player_feedback.txt",
        provider=MockCompetitorSummaryProvider(),
    )
    exported = json.loads(result.json_export)

    assert result.opportunities_and_risks == ()
    assert result.recommendation_candidates == ()
    assert result.executive_snapshot.items == ()
    assert "No supported opportunity or risk findings" in result.markdown
    assert "No supported recommendation candidates" in result.markdown
    assert "No executive snapshot items were generated" in result.markdown
    assert exported["opportunities_and_risks"] == []
    assert exported["recommendation_candidates"] == []
    assert exported["executive_snapshot"]["items"] == []


def test_custom_analysis_reports_no_matching_feedback_theme() -> None:
    competitor_csv, _ = _custom_uploads()

    with raises(
        AnalysisPipelineError, match="No deterministic player-feedback"
    ) as exc_info:
        run_custom_analysis(
            project_title="Custom Hades",
            competitor_csv=competitor_csv,
            competitor_filename="competitors.csv",
            feedback_txt=b"Source\tThe art direction is colorful.",
            feedback_filename="player_feedback.txt",
            provider=MockCompetitorSummaryProvider(),
        )

    assert exc_info.value.kind == "input_validation"


class _ProviderExecutionFailure:
    def summarize(self, project: NormalizedProject) -> CompetitorSummary:
        raise ProviderExecutionError("Safe provider execution failure.")


def test_analysis_service_preserves_provider_execution_kind() -> None:
    competitor_csv, feedback_txt = _custom_uploads()

    with raises(AnalysisPipelineError, match="provider execution") as exc_info:
        run_custom_analysis(
            project_title="Custom Hades",
            competitor_csv=competitor_csv,
            competitor_filename="competitors.csv",
            feedback_txt=feedback_txt,
            feedback_filename="player_feedback.txt",
            provider=_ProviderExecutionFailure(),
        )

    assert exc_info.value.kind == "provider_execution"
