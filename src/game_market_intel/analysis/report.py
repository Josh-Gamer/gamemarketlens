"""Render the validated Phase 2A result as inspectable Markdown."""

from datetime import datetime

from game_market_intel.models import (
    CompetitorSummary,
    NormalizedProject,
    PlayerFeedbackTheme,
)

DEFAULT_INPUT_LIMITATION = (
    "Bundled inputs are illustrative and are not statistically representative."
)


def _escape_markdown(value: str) -> str:
    escaped = value.replace("\\", "\\\\")
    for character in ("`", "*", "_", "{", "}", "[", "]", "<", ">", "#", "|"):
        escaped = escaped.replace(character, f"\\{character}")
    return escaped


def render_markdown_report(
    project: NormalizedProject,
    summary: CompetitorSummary,
    themes: tuple[PlayerFeedbackTheme, ...],
    generated_at: datetime,
    *,
    input_limitation: str = DEFAULT_INPUT_LIMITATION,
) -> str:
    """Create a report with citations resolving to a local evidence register."""

    if summary.provider == "mock":
        generation_note = (
            "> Generated fully offline; no live research or external API call "
            "was performed."
        )
        summary_heading = "## Mock cited competitor summary"
    else:
        generation_note = (
            "> Generated from bounded supplied inputs with the configured OpenAI "
            "provider; no live research or scraping was performed."
        )
        summary_heading = "## OpenAI cited competitor summary"

    lines = [
        f"# {_escape_markdown(project.game.name)} market intelligence brief",
        "",
        generation_note,
        "",
        "## Analysis trace",
        "",
        f"- Generated: {generated_at.isoformat()}",
        f"- Provider: `{summary.provider}`",
        f"- Model: `{summary.model}`",
        f"- Prompt contract: `{summary.prompt_version}`",
        "- Feedback analyzer: `deterministic-keyword-rules-v1`",
        "",
        "## Scope and limitations",
        "",
        f"- Competitor records: {len(project.competitors)}",
        f"- Player-feedback records analyzed: {len(project.player_feedback)}",
        f"- Player-feedback themes generated: {len(themes)}",
        (
            "- Theme and sentiment labels are deterministic analysis/inference "
            "from supplied text, not observed facts or representative measurements."
        ),
        f"- {_escape_markdown(input_limitation)}",
        "",
        summary_heading,
        "",
        _escape_markdown(summary.overview),
        "",
    ]
    for claim in summary.claims:
        citations = ", ".join(f"[{item}]" for item in claim.evidence_ids)
        lines.append(f"- {_escape_markdown(claim.text)} {citations}")

    lines.extend(
        [
            "",
            "## Player feedback themes (analysis/inference)",
            "",
            (
                "> Themes and sentiment labels below are inferred from the bounded "
                "feedback records; they are not directly observed facts."
            ),
            "",
        ]
    )
    for theme in themes:
        citations = ", ".join(f"[{item}]" for item in theme.evidence_ids)
        lines.extend(
            [
                f"### {_escape_markdown(theme.title)}",
                "",
                "- Classification: `analysis/inference`",
                f"- Inferred sentiment: `{theme.sentiment}`",
                f"- Analysis: {_escape_markdown(theme.analysis)} {citations}",
                "",
            ]
        )

    lines.extend(["## Evidence register", "", "### Competitor evidence", ""])
    for competitor in project.competitors:
        lines.extend(
            [
                f"#### [{competitor.evidence_id}] {_escape_markdown(competitor.name)}",
                "",
                (
                    f"Source: [{_escape_markdown(competitor.source_label)}]"
                    f"({competitor.source_url})"
                ),
                "",
                f"> Genre: {_escape_markdown(competitor.genre)}",
                ">",
                f"> Platforms: {_escape_markdown(', '.join(competitor.platforms))}",
                ">",
                f"> Positioning: {_escape_markdown(competitor.positioning)}",
                ">",
                (
                    "> Differentiators: "
                    f"{_escape_markdown(', '.join(competitor.differentiators))}"
                ),
                "",
            ]
        )

    lines.extend(["### Player-feedback evidence", ""])
    for feedback in project.player_feedback:
        lines.extend(
            [
                f"#### [{feedback.evidence_id}] "
                f"{_escape_markdown(feedback.source_label)}",
                "",
                f"> {_escape_markdown(feedback.text)}",
                "",
            ]
        )
    return "\n".join(lines).rstrip() + "\n"
