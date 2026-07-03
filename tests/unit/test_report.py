from datetime import UTC, datetime
from pathlib import Path

from game_market_intel.analysis import (
    analyze_opportunities_and_risks,
    analyze_player_feedback,
    analyze_recommendation_candidates,
    build_executive_snapshot,
    build_source_register,
    render_markdown_report,
)
from game_market_intel.ingestion import load_sample_inputs, normalize_inputs
from game_market_intel.llm import MockCompetitorSummaryProvider

SAMPLE_DIR = Path(__file__).resolve().parents[2] / "data" / "sample"


def test_report_renders_executive_snapshot_between_scope_and_matrix() -> None:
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

    markdown = render_markdown_report(
        project,
        summary,
        themes,
        opportunities_and_risks,
        recommendation_candidates,
        executive_snapshot,
        build_source_register(project),
        datetime(2026, 6, 29, 8, 0, tzinfo=UTC),
    )

    scope_start = markdown.index("## Scope and limitations")
    snapshot_start = markdown.index("## Executive snapshot (analysis/inference)")
    matrix_start = markdown.index("## Competitor comparison matrix")
    snapshot_section = markdown[snapshot_start:matrix_start]

    assert scope_start < snapshot_start < matrix_start
    assert "deterministically derived from already validated analysis outputs" in (
        snapshot_section
    )
    assert "not GTM strategy, localization advice, market sizing" in snapshot_section
    assert "Primary opportunity signal" in snapshot_section
    assert "Primary risk signal" in snapshot_section
    assert "Candidate follow-up signal" in snapshot_section
    assert (
        "Evidence coverage: 3 snapshot items cite resolved normalized evidence IDs"
        in (snapshot_section)
    )
    assert "should launch" not in snapshot_section
    assert "proven market opportunity" not in snapshot_section
