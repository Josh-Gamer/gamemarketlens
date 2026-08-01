from datetime import UTC, datetime
from pathlib import Path

from pydantic import AnyHttpUrl

from game_market_intel.analysis import (
    build_competitor_comparison_matrix,
    build_source_register,
    render_markdown_report,
)
from game_market_intel.ingestion import load_sample_inputs, normalize_inputs
from game_market_intel.models import (
    CompetitorSummary,
    ExecutiveSnapshot,
    GameInput,
    NormalizedCompetitor,
    NormalizedPlayerFeedback,
    NormalizedProject,
    PlayerFeedbackTheme,
    SummaryClaim,
)

SAMPLE_DIR = Path(__file__).resolve().parents[2] / "data" / "sample"


def test_competitor_matrix_is_derived_from_normalized_competitors() -> None:
    project = normalize_inputs(*load_sample_inputs(SAMPLE_DIR))

    matrix = build_competitor_comparison_matrix(project)

    assert len(matrix) == len(project.competitors)
    for row, competitor in zip(matrix, project.competitors, strict=True):
        assert row.name == competitor.name
        assert row.genre == competitor.genre
        assert row.platforms == competitor.platforms
        assert row.positioning == competitor.positioning
        assert row.differentiators == competitor.differentiators
        assert row.evidence_id == competitor.evidence_id
        assert row.as_display_record() == {
            "Competitor": competitor.name,
            "Genre": competitor.genre,
            "Platforms": ", ".join(competitor.platforms),
            "Positioning": competitor.positioning,
            "Differentiators": ", ".join(competitor.differentiators),
            "Evidence ID": competitor.evidence_id,
        }


def test_markdown_matrix_escapes_table_pipes_and_newlines() -> None:
    project = NormalizedProject(
        game=GameInput(
            name="Pipe Test",
            genre="Action",
            platforms=("PC",),
            target_market="North America",
            audience="Core players",
            business_question="How should the concept be compared?",
            source_label="Unit fixture",
        ),
        competitors=(
            NormalizedCompetitor(
                name="Rival | Alpha",
                genre="Action RPG\nHybrid",
                platforms=("PC | Console", "Switch\nMobile"),
                positioning="Positioned | around\nfast runs",
                differentiators=("Build | variety", "story\nhooks"),
                source_label="Unit competitor",
                source_url=AnyHttpUrl("https://example.com/rival-alpha"),
                evidence_id="cmp-111111111111",
            ),
        ),
        player_feedback=(
            NormalizedPlayerFeedback(
                text="Combat feels responsive.",
                source_label="Unit feedback",
                evidence_id="fb-222222222222",
            ),
        ),
    )
    summary = CompetitorSummary(
        overview="Fixture summary.",
        claims=(
            SummaryClaim(
                text="Fixture claim.",
                evidence_ids=("cmp-111111111111",),
            ),
        ),
        provider="mock",
        model="unit-test-model",
        prompt_version="unit-test-prompt-v1",
    )
    themes = (
        PlayerFeedbackTheme(
            title="Combat feel",
            sentiment="positive",
            analysis="The supplied feedback references responsive combat.",
            evidence_ids=("fb-222222222222",),
        ),
    )

    markdown = render_markdown_report(
        project,
        summary,
        themes,
        (),
        (),
        ExecutiveSnapshot(coverage_note="No executive snapshot items were generated."),
        build_source_register(project),
        datetime(2026, 6, 27, 8, 0, tzinfo=UTC),
    )
    matrix_section = markdown[
        markdown.index("## Competitor comparison matrix") : markdown.index(
            "## Mock cited competitor summary"
        )
    ]

    assert (
        "| Rival \\| Alpha | Action RPG Hybrid | PC \\| Console, Switch Mobile "
        "| Positioned \\| around fast runs | Build \\| variety, story hooks "
        "| [cmp-111111111111] |"
    ) in matrix_section
    assert "Action RPG\nHybrid" not in matrix_section
    assert "story\nhooks" not in matrix_section
    assert "#### [cmp-111111111111] Rival \\| Alpha" in markdown
