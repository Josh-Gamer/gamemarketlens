import json
from datetime import UTC, datetime
from pathlib import Path

from pytest import MonkeyPatch, raises

from game_market_intel.analysis import (
    analyze_opportunities_and_risks,
    analyze_player_feedback,
    analyze_recommendation_candidates,
    build_evidence_citation_audit,
    build_executive_snapshot,
    build_source_register,
    render_json_export,
)
from game_market_intel.ingestion import load_sample_inputs, normalize_inputs
from game_market_intel.llm import MockCompetitorSummaryProvider
from game_market_intel.models import (
    CompetitorSummary,
    ExecutiveSnapshot,
    NormalizedProject,
    OpportunityRiskItem,
    PlayerFeedbackTheme,
    RecommendationCandidate,
    SummaryClaim,
)

SAMPLE_DIR = Path(__file__).resolve().parents[2] / "data" / "sample"


def _expected_evidence_audit(
    project: NormalizedProject,
    summary: CompetitorSummary,
    themes: tuple[PlayerFeedbackTheme, ...],
    opportunities_and_risks: tuple[OpportunityRiskItem, ...],
    recommendation_candidates: tuple[RecommendationCandidate, ...],
    executive_snapshot: ExecutiveSnapshot,
) -> list[dict[str, object]]:
    return [
        {
            "analysis_output": row.analysis_output,
            "item": row.item,
            "evidence_scope": row.evidence_scope,
            "resolved_evidence_ids": list(row.evidence_ids),
        }
        for row in build_evidence_citation_audit(
            project,
            summary,
            themes,
            opportunities_and_risks,
            recommendation_candidates,
            executive_snapshot,
        )
    ]


def _expected_source_register(project: NormalizedProject) -> list[dict[str, object]]:
    return [row.model_dump(mode="json") for row in build_source_register(project)]


def _expected_analysis_trace(
    summary: CompetitorSummary,
    generated_at: datetime,
) -> dict[str, str]:
    return {
        "generated_at": generated_at.isoformat().replace("+00:00", "Z"),
        "provider": summary.provider,
        "model": summary.model,
        "prompt_version": summary.prompt_version,
        "feedback_analyzer_version": "deterministic-keyword-rules-v1",
        "opportunity_risk_analyzer_version": (
            "deterministic-opportunity-risk-rules-v1"
        ),
        "recommendation_candidate_analyzer_version": (
            "deterministic-recommendation-candidate-rules-v1"
        ),
        "executive_snapshot_analyzer_version": "deterministic-executive-snapshot-v1",
    }


def test_json_export_has_explicit_safe_contract(monkeypatch: MonkeyPatch) -> None:
    secret = "must-not-appear-in-export"
    monkeypatch.setenv("OPENAI_API_KEY", secret)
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
    source_register = build_source_register(project)
    generated_at = datetime(2026, 6, 23, 8, 0, tzinfo=UTC)

    exported = render_json_export(
        project,
        summary,
        themes,
        opportunities_and_risks,
        recommendation_candidates,
        executive_snapshot,
        source_register,
        generated_at,
        "# Offline report\n",
    )
    payload = json.loads(exported)

    assert set(payload) == {
        "schema_version",
        "normalized_inputs",
        "competitor_summary",
        "player_feedback_themes",
        "opportunities_and_risks",
        "recommendation_candidates",
        "executive_snapshot",
        "evidence_audit",
        "source_register",
        "analysis_trace",
        "provider_metadata",
        "generated_at",
        "markdown",
    }
    assert payload["schema_version"] == "3c.3"
    assert payload["normalized_inputs"]["game"]["name"] == "Hades"
    assert payload["competitor_summary"]["provider"] == "mock"
    assert payload["player_feedback_themes"]
    assert payload["opportunities_and_risks"] == [
        finding.model_dump(mode="json") for finding in opportunities_and_risks
    ]
    assert payload["recommendation_candidates"] == [
        candidate.model_dump(mode="json") for candidate in recommendation_candidates
    ]
    assert payload["executive_snapshot"] == executive_snapshot.model_dump(mode="json")
    assert payload["evidence_audit"] == _expected_evidence_audit(
        project,
        summary,
        themes,
        opportunities_and_risks,
        recommendation_candidates,
        executive_snapshot,
    )
    assert payload["source_register"] == _expected_source_register(project)
    assert payload["analysis_trace"] == _expected_analysis_trace(
        summary,
        generated_at,
    )
    assert payload["provider_metadata"] == {
        "provider": "mock",
        "model": "deterministic-mock-v1",
        "prompt_version": "mock-competitor-summary-v1",
        "mode": "offline",
    }
    assert payload["generated_at"] == "2026-06-23T08:00:00Z"
    assert payload["markdown"] == "# Offline report"
    assert secret not in exported


def test_json_export_represents_openai_mode_without_secrets(
    monkeypatch: MonkeyPatch,
) -> None:
    credential_marker = "export-credential-placeholder"
    monkeypatch.setenv("OPENAI_API_KEY", credential_marker)
    project = normalize_inputs(*load_sample_inputs(SAMPLE_DIR))
    mock_summary = MockCompetitorSummaryProvider().summarize(project)
    summary = CompetitorSummary(
        overview=mock_summary.overview,
        claims=mock_summary.claims,
        provider="openai",
        model="unit-test-model",
        prompt_version="openai-competitor-summary-v1",
    )
    themes = analyze_player_feedback(project.player_feedback)
    opportunities_and_risks = analyze_opportunities_and_risks(project, themes)
    recommendation_candidates = analyze_recommendation_candidates(
        project, opportunities_and_risks
    )
    executive_snapshot = build_executive_snapshot(
        opportunities_and_risks, recommendation_candidates
    )
    source_register = build_source_register(project)
    generated_at = datetime(2026, 6, 23, 8, 0, tzinfo=UTC)

    exported = render_json_export(
        project,
        summary,
        themes,
        opportunities_and_risks,
        recommendation_candidates,
        executive_snapshot,
        source_register,
        generated_at,
        "# OpenAI report\n",
    )
    payload = json.loads(exported)

    assert payload["schema_version"] == "3c.3"
    assert payload["opportunities_and_risks"] == [
        finding.model_dump(mode="json") for finding in opportunities_and_risks
    ]
    assert payload["recommendation_candidates"] == [
        candidate.model_dump(mode="json") for candidate in recommendation_candidates
    ]
    assert payload["executive_snapshot"] == executive_snapshot.model_dump(mode="json")
    assert payload["evidence_audit"] == _expected_evidence_audit(
        project,
        summary,
        themes,
        opportunities_and_risks,
        recommendation_candidates,
        executive_snapshot,
    )
    assert payload["source_register"] == _expected_source_register(project)
    assert payload["analysis_trace"] == _expected_analysis_trace(
        summary,
        generated_at,
    )
    assert payload["provider_metadata"] == {
        "provider": "openai",
        "model": "unit-test-model",
        "prompt_version": "openai-competitor-summary-v1",
        "mode": "online",
    }
    assert credential_marker not in exported


def test_json_export_rejects_unknown_evidence_audit_ids() -> None:
    project = normalize_inputs(*load_sample_inputs(SAMPLE_DIR))
    mock_summary = MockCompetitorSummaryProvider().summarize(project)
    summary = CompetitorSummary(
        overview=mock_summary.overview,
        claims=(
            SummaryClaim(
                text="This invalid claim should not enter JSON.",
                evidence_ids=("cmp-000000000000",),
            ),
        ),
        provider="mock",
        model="invalid-audit-fixture",
        prompt_version="invalid-audit-fixture-v1",
    )
    themes = analyze_player_feedback(project.player_feedback)
    opportunities_and_risks = analyze_opportunities_and_risks(project, themes)
    recommendation_candidates = analyze_recommendation_candidates(
        project, opportunities_and_risks
    )
    executive_snapshot = build_executive_snapshot(
        opportunities_and_risks, recommendation_candidates
    )
    source_register = build_source_register(project)

    with raises(ValueError, match="unknown evidence IDs"):
        render_json_export(
            project,
            summary,
            themes,
            opportunities_and_risks,
            recommendation_candidates,
            executive_snapshot,
            source_register,
            datetime(2026, 6, 23, 8, 0, tzinfo=UTC),
            "# Invalid report\n",
        )
