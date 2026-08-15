"""Pure typed export and Markdown rendering for combined IGDB/Wikidata reports."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from game_market_intel.models import ContractModel
from game_market_intel.research_reports.fact_budgets import G11cPublicationMode
from game_market_intel.research_reports.g11c_comparison import G11cConflictGroup
from game_market_intel.research_reports.models import AutomaticResearchReportExport

G11cSourceErrorCode = Literal[
    "identity_authentication",
    "source_timeout",
    "source_rate_limited",
    "source_upstream",
    "source_response_invalid",
]


class G11cSourceCoverageItem(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    provider: Literal["igdb", "wikidata"]
    status: Literal["collected", "unavailable", "failed"]
    source_id: str | None = Field(default=None, pattern=r"^src-[0-9a-f]{12}$")
    source_error_code: G11cSourceErrorCode | None = None
    explanation: str = Field(min_length=1, max_length=400)


class G11cSourceCoverage(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    requested_source_count: Literal[2] = 2
    collected_source_count: Literal[1, 2]
    publication_mode: G11cPublicationMode
    independent_triangulation: Literal[False] = False
    sources: tuple[G11cSourceCoverageItem, G11cSourceCoverageItem]
    limitation_codes: tuple[
        Literal["source_local_fact_representation_incomplete"], ...
    ] = ()


class G11cSourceRevalidation(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    provider: Literal["igdb", "wikidata"]
    status: Literal["revalidated", "unavailable", "failed"]
    source_error_code: G11cSourceErrorCode | None = None


class G11cSelectionBinding(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    binding_mode: Literal[
        "stateless_self_consistency_and_fresh_source_revalidation"
    ] = "stateless_self_consistency_and_fresh_source_revalidation"
    selected_match_id: str
    selected_title: str
    match_classification: Literal["strong_match", "possible_match"]
    aggregation_revision: str
    selection_revision: int
    source_revalidation_status: tuple[G11cSourceRevalidation, G11cSourceRevalidation]
    fresh_cross_source_relation: Literal["revalidated", "relation_unverified"]
    historical_aggregation_revalidated: Literal[False] = False


class SelectedIgdbWikidataResearchReportJsonExport(ContractModel):
    """Operation-specific outer wrapper; the nested report schema stays unchanged."""

    model_config = ConfigDict(
        extra="forbid", frozen=True, strict=True, str_strip_whitespace=False
    )

    schema_version: Literal["selected_igdb_wikidata_research_report_v1"] = (
        "selected_igdb_wikidata_research_report_v1"
    )
    selection_binding: G11cSelectionBinding
    source_coverage: G11cSourceCoverage
    conflict_groups: tuple[G11cConflictGroup, ...] = Field(max_length=3)
    report: AutomaticResearchReportExport
    markdown: str = Field(min_length=1, max_length=1_048_576)


def _single_line(value: str) -> str:
    return value.replace("\r\n", " ").replace("\r", " ").replace("\n", " ")


def _table_cell_literal(value: str) -> str:
    escaped = {
        "&": "&amp;",
        "\\": "&#92;",
        "|": "&#124;",
        "`": "&#96;",
        "*": "&#42;",
        "_": "&#95;",
        "[": "&#91;",
        "]": "&#93;",
        "(": "&#40;",
        ")": "&#41;",
        "!": "&#33;",
        "<": "&lt;",
        ">": "&gt;",
        "~": "&#126;",
    }
    return "".join(
        escaped.get(character, character) for character in _single_line(value)
    )


def _optional_table_cell_literal(value: str | None) -> str:
    return "—" if value is None else _table_cell_literal(value)


def _inline_code_literal(value: str) -> str:
    content = _single_line(value)
    longest_run = 0
    current_run = 0
    for character in content:
        if character == "`":
            current_run += 1
            longest_run = max(longest_run, current_run)
        else:
            current_run = 0
    fence = "`" * (longest_run + 1)
    padded = content.startswith(("`", " ")) or content.endswith(("`", " "))
    interior_padding = " " if padded else ""
    return f"{fence}{interior_padding}{content}{interior_padding}{fence}"


def render_selected_igdb_wikidata_outer_markdown(
    binding: G11cSelectionBinding,
    coverage: G11cSourceCoverage,
    groups: tuple[G11cConflictGroup, ...],
    nested_markdown: str,
) -> str:
    """Render the exact current G11C public outer Markdown bytes."""

    lines = [
        "## Source coverage and unresolved differences",
        "",
        (
            "This technical-preview wrapper records fresh exact-source coverage, "
            "relation revalidation, and conservative deterministic differences. "
            "The nested automatic-report contract remains unchanged."
        ),
        "",
        "### Requested-source coverage",
        "",
        f"- Publication mode: {_inline_code_literal(coverage.publication_mode)}",
        "- Independent triangulation: `false`",
        "",
        "| Source | Status | Source ID | Error code | Explanation |",
        "|---|---|---|---|---|",
    ]
    lines.extend(
        f"| {_table_cell_literal(item.provider.upper())} | "
        f"{_table_cell_literal(item.status)} | "
        f"{_optional_table_cell_literal(item.source_id)} | "
        f"{_optional_table_cell_literal(item.source_error_code)} | "
        f"{_table_cell_literal(item.explanation)} |"
        for item in coverage.sources
    )
    lines.extend(("", "### Unresolved material differences", ""))
    if groups:
        for group in groups:
            lines.extend(
                (
                    "#### Difference: "
                    f"{_inline_code_literal(group.comparison_field)} — "
                    f"{_inline_code_literal(group.conflict_group_id)}",
                    "",
                    f"- Status: {_inline_code_literal(group.status)}",
                )
            )
            for observation in group.observations:
                values = (
                    ", ".join(
                        _inline_code_literal(value)
                        for value in observation.canonical_values
                    )
                    if observation.canonical_values
                    else "None observed"
                )
                lines.append(
                    "- Provider "
                    f"{_inline_code_literal(observation.provider.upper())}: "
                    f"{values}; locator {_inline_code_literal(observation.locator)}"
                )
            lines.append("")
    else:
        lines.extend(
            ("No deterministic unresolved-difference groups were emitted.", "")
        )
    if coverage.limitation_codes:
        lines.extend(
            (
                "Comparison limitation codes: "
                + ", ".join(
                    _inline_code_literal(code) for code in coverage.limitation_codes
                ),
                "",
            )
        )
    lines.extend(
        (
            "### Selection binding",
            "",
            f"- Selected match ID: {_inline_code_literal(binding.selected_match_id)}",
            f"- Selected title: {_inline_code_literal(binding.selected_title)}",
            f"- Classification: {_inline_code_literal(binding.match_classification)}",
            "- Aggregation revision: "
            f"{_inline_code_literal(binding.aggregation_revision)}",
            "- Selection revision: "
            f"{_inline_code_literal(str(binding.selection_revision))}",
            "- Fresh cross-source relation: "
            f"{_inline_code_literal(binding.fresh_cross_source_relation)}",
            "",
            "---",
            "",
            nested_markdown.strip(),
        )
    )
    return "\n".join(lines) + "\n"
