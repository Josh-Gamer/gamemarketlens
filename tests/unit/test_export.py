import json
from datetime import UTC, datetime
from pathlib import Path

from pytest import MonkeyPatch

from game_market_intel.analysis import (
    analyze_opportunities_and_risks,
    analyze_player_feedback,
    analyze_recommendation_candidates,
    render_json_export,
)
from game_market_intel.ingestion import load_sample_inputs, normalize_inputs
from game_market_intel.llm import MockCompetitorSummaryProvider
from game_market_intel.models import CompetitorSummary

SAMPLE_DIR = Path(__file__).resolve().parents[2] / "data" / "sample"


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
    generated_at = datetime(2026, 6, 23, 8, 0, tzinfo=UTC)

    exported = render_json_export(
        project,
        summary,
        themes,
        opportunities_and_risks,
        recommendation_candidates,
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
        "provider_metadata",
        "generated_at",
        "markdown",
    }
    assert payload["schema_version"] == "2j.1"
    assert payload["normalized_inputs"]["game"]["name"] == "Hades"
    assert payload["competitor_summary"]["provider"] == "mock"
    assert payload["player_feedback_themes"]
    assert payload["opportunities_and_risks"] == [
        finding.model_dump(mode="json") for finding in opportunities_and_risks
    ]
    assert payload["recommendation_candidates"] == [
        candidate.model_dump(mode="json") for candidate in recommendation_candidates
    ]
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
    generated_at = datetime(2026, 6, 23, 8, 0, tzinfo=UTC)

    exported = render_json_export(
        project,
        summary,
        themes,
        opportunities_and_risks,
        recommendation_candidates,
        generated_at,
        "# OpenAI report\n",
    )
    payload = json.loads(exported)

    assert payload["schema_version"] == "2j.1"
    assert payload["opportunities_and_risks"] == [
        finding.model_dump(mode="json") for finding in opportunities_and_risks
    ]
    assert payload["recommendation_candidates"] == [
        candidate.model_dump(mode="json") for candidate in recommendation_candidates
    ]
    assert payload["provider_metadata"] == {
        "provider": "openai",
        "model": "unit-test-model",
        "prompt_version": "openai-competitor-summary-v1",
        "mode": "online",
    }
    assert credential_marker not in exported
