"""Render the validated analysis result as inspectable Markdown."""

from datetime import datetime

from game_market_intel.analysis.competitors import (
    build_competitor_comparison_matrix,
)
from game_market_intel.analysis.evidence_audit import build_evidence_citation_audit
from game_market_intel.analysis.executive_snapshot import (
    EXECUTIVE_SNAPSHOT_ANALYZER_VERSION,
)
from game_market_intel.analysis.feedback import FEEDBACK_ANALYZER_VERSION
from game_market_intel.analysis.opportunities import OPPORTUNITY_RISK_ANALYZER_VERSION
from game_market_intel.analysis.recommendations import (
    RECOMMENDATION_CANDIDATE_ANALYZER_VERSION,
)
from game_market_intel.models import (
    CompetitorSummary,
    ExecutiveSnapshot,
    NormalizedProject,
    OpportunityRiskItem,
    PlayerFeedbackTheme,
    RecommendationCandidate,
    SourceRegisterRow,
)

DEFAULT_INPUT_LIMITATION = (
    "Bundled inputs are illustrative and are not statistically representative."
)


def _escape_markdown(value: str) -> str:
    escaped = value.replace("\\", "\\\\")
    for character in ("`", "*", "_", "{", "}", "[", "]", "<", ">", "#", "|"):
        escaped = escaped.replace(character, f"\\{character}")
    return escaped


def _escape_table_cell(value: str) -> str:
    single_line = value.replace("\r\n", " ").replace("\n", " ").replace("\r", " ")
    return _escape_markdown(single_line)


def _display_optional_source(value: object | None) -> str:
    return "Not supplied" if value is None else str(value)


def _snapshot_signal_label(item_type: str) -> str:
    labels = {
        "opportunity_signal": "Primary opportunity signal",
        "risk_signal": "Primary risk signal",
        "recommendation_candidate_signal": "Candidate follow-up signal",
    }
    return labels[item_type]


def render_markdown_report(
    project: NormalizedProject,
    summary: CompetitorSummary,
    themes: tuple[PlayerFeedbackTheme, ...],
    opportunities_and_risks: tuple[OpportunityRiskItem, ...],
    recommendation_candidates: tuple[RecommendationCandidate, ...],
    executive_snapshot: ExecutiveSnapshot,
    source_register: tuple[SourceRegisterRow, ...],
    generated_at: datetime,
    *,
    input_limitation: str = DEFAULT_INPUT_LIMITATION,
) -> str:
    """Create a report with citations resolving to a local evidence register."""

    audit_rows = build_evidence_citation_audit(
        project,
        summary,
        themes,
        opportunities_and_risks,
        recommendation_candidates,
        executive_snapshot,
    )

    executive_snapshot_lines = [
        "## Executive snapshot (analysis/inference)",
        "",
        (
            "> This snapshot is deterministically derived from already validated "
            "analysis outputs and supporting evidence. It is not GTM strategy, "
            "localization advice, market sizing, or a guaranteed business "
            "recommendation."
        ),
        "",
    ]
    for item in executive_snapshot.items:
        citations = ", ".join(f"[{evidence_id}]" for evidence_id in item.evidence_ids)
        executive_snapshot_lines.append(
            f"- {_snapshot_signal_label(item.item_type)}: "
            f"{_escape_markdown(item.label)} - "
            f"{_escape_markdown(item.summary)} {citations}"
        )
    executive_snapshot_lines.extend(
        [
            (
                "- Evidence coverage: "
                f"{_escape_markdown(executive_snapshot.coverage_note)}"
            ),
            "",
        ]
    )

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
        f"- Feedback analyzer: `{FEEDBACK_ANALYZER_VERSION}`",
        f"- Opportunity/risk analyzer: `{OPPORTUNITY_RISK_ANALYZER_VERSION}`",
        (
            "- Recommendation-candidate analyzer: "
            f"`{RECOMMENDATION_CANDIDATE_ANALYZER_VERSION}`"
        ),
        f"- Executive snapshot analyzer: `{EXECUTIVE_SNAPSHOT_ANALYZER_VERSION}`",
        "",
        "## Project context (user-supplied)",
        "",
        (
            "> These fields are supplied project context for scoping the "
            "analysis; they are not observed market facts or external research."
        ),
        "",
        f"- Target market: {_escape_markdown(project.game.target_market)}",
        f"- Platforms: {_escape_markdown(', '.join(project.game.platforms))}",
        f"- Genre: {_escape_markdown(project.game.genre)}",
        f"- Audience: {_escape_markdown(project.game.audience)}",
        (f"- Business question: {_escape_markdown(project.game.business_question)}"),
        "",
        "## Scope and limitations",
        "",
        f"- Competitor records: {len(project.competitors)}",
        f"- Player-feedback records analyzed: {len(project.player_feedback)}",
        f"- Player-feedback themes generated: {len(themes)}",
        f"- Opportunity/risk findings generated: {len(opportunities_and_risks)}",
        f"- Recommendation candidates generated: {len(recommendation_candidates)}",
        f"- Executive snapshot items generated: {len(executive_snapshot.items)}",
        (
            "- Theme, sentiment, opportunity, risk, recommendation-candidate, "
            "and executive-snapshot labels are deterministic analysis/inference "
            "from supplied inputs and validated evidence, not observed facts or "
            "representative measurements."
        ),
        f"- {_escape_markdown(input_limitation)}",
        "",
        *executive_snapshot_lines,
        "## Competitor comparison matrix",
        "",
        (
            "| Competitor | Genre | Platforms | Positioning | Differentiators | "
            "Evidence ID |"
        ),
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for row in build_competitor_comparison_matrix(project):
        lines.append(
            "| "
            + " | ".join(
                (
                    _escape_table_cell(row.name),
                    _escape_table_cell(row.genre),
                    _escape_table_cell(", ".join(row.platforms)),
                    _escape_table_cell(row.positioning),
                    _escape_table_cell(", ".join(row.differentiators)),
                    f"[{row.evidence_id}]",
                )
            )
            + " |"
        )

    lines.extend(
        [
            "",
            summary_heading,
            "",
            _escape_markdown(summary.overview),
            "",
        ]
    )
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

    lines.extend(
        [
            "## Opportunities and risks (analysis/inference)",
            "",
            (
                "> Findings below are deterministic analysis/inference from "
                "supplied competitor and feedback evidence; they are not "
                "recommendations, market sizing, or GTM/localization advice."
            ),
            "",
        ]
    )
    if opportunities_and_risks:
        for finding in opportunities_and_risks:
            citations = ", ".join(f"[{item}]" for item in finding.evidence_ids)
            kind_label = finding.kind.capitalize()
            lines.extend(
                [
                    f"### {kind_label}: {_escape_markdown(finding.title)}",
                    "",
                    "- Classification: `analysis/inference`",
                    f"- Analysis: {_escape_markdown(finding.analysis)} {citations}",
                    "",
                ]
            )
    else:
        lines.extend(
            [
                "No supported opportunity or risk findings were generated from "
                "the supplied evidence.",
                "",
            ]
        )

    lines.extend(
        [
            "## Recommendation candidates (analysis/inference)",
            "",
            (
                "> These candidates are deterministic analysis/inference from "
                "supplied evidence. They are not GTM strategy, localization "
                "advice, market sizing, or guaranteed business recommendations."
            ),
            "",
        ]
    )
    if recommendation_candidates:
        for candidate in recommendation_candidates:
            citations = ", ".join(
                f"[{item}]" for item in candidate.supporting_evidence_ids
            )
            lines.extend(
                [
                    f"### Candidate: {_escape_markdown(candidate.title)}",
                    "",
                    f"- Classification: `{candidate.classification}`",
                    f"- Type: `{candidate.recommendation_type}`",
                    f"- Rationale: {_escape_markdown(candidate.rationale)}",
                    f"- Caveat: {_escape_markdown(candidate.caveat)}",
                    f"- Supporting evidence: {citations}",
                    "",
                ]
            )
    else:
        lines.extend(
            [
                (
                    "No supported recommendation candidates were generated from "
                    "the supplied evidence."
                ),
                "",
            ]
        )

    lines.extend(
        [
            "## Evidence audit / citation coverage map",
            "",
            (
                "This map is derived from already validated analysis outputs; "
                "it adds no new claims beyond showing which evidence IDs each "
                "output cites."
            ),
            "",
            ("| Analysis output | Item | Evidence scope | Resolved evidence IDs |"),
            "| --- | --- | --- | --- |",
        ]
    )
    for audit_row in audit_rows:
        citations = ", ".join(f"[{item}]" for item in audit_row.evidence_ids)
        lines.append(
            "| "
            + " | ".join(
                (
                    _escape_table_cell(audit_row.analysis_output),
                    _escape_table_cell(audit_row.item),
                    _escape_table_cell(audit_row.evidence_scope),
                    citations,
                )
            )
            + " |"
        )

    lines.extend(
        [
            "",
            "## Source register",
            "",
            (
                "This register is derived from supplied source metadata on "
                "normalized evidence records. It is not source credibility "
                "scoring, input quality scoring, upload diagnostics, "
                "validation scoring, or dataset readiness assessment."
            ),
            "",
            (
                "| Source label | Source type | Source URL | Evidence scope | "
                "Evidence IDs |"
            ),
            "| --- | --- | --- | --- | --- |",
        ]
    )
    for source_row in source_register:
        citations = ", ".join(f"[{item}]" for item in source_row.evidence_ids)
        lines.append(
            "| "
            + " | ".join(
                (
                    _escape_table_cell(source_row.source_label),
                    _escape_table_cell(
                        _display_optional_source(source_row.source_type)
                    ),
                    _escape_table_cell(_display_optional_source(source_row.source_url)),
                    _escape_table_cell(source_row.evidence_scope),
                    citations,
                )
            )
            + " |"
        )

    lines.extend(["", "## Evidence register", "", "### Competitor evidence", ""])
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
            ]
        )
        if feedback.source_type is not None:
            lines.append(f"> Source type: {_escape_markdown(feedback.source_type)}")
            lines.append(">")
        if feedback.source_url is not None:
            lines.append(f"> Source URL: {_escape_markdown(str(feedback.source_url))}")
            lines.append(">")
        lines.extend(
            [
                f"> {_escape_markdown(feedback.text)}",
                "",
            ]
        )
    return "\n".join(lines).rstrip() + "\n"
