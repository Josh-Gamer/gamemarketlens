"""Strict outer export for the G11C combined/partial profile report."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import ConfigDict, Field

from game_market_intel.api.research_report_examples import (
    research_report_run_metadata,
    validated_research_report_export,
)
from game_market_intel.models import ContractModel
from game_market_intel.research_reports.g11c_comparison import G11cConflictGroup
from game_market_intel.research_reports.models import AutomaticResearchReportExport
from game_market_intel.services.research_reports import ResearchReportPipelineError
from game_market_intel.services.selected_igdb_wikidata_research_report import (
    G11cSelectionBinding,
    G11cSourceCoverage,
    SelectedIgdbWikidataResearchReportRequest,
    SelectedIgdbWikidataResearchReportResult,
)

IGDB_WIKIDATA_GAME_PROFILE_REPORT_PATH = (
    "/api/research-reports/igdb-wikidata-game-profile"
)


class SelectedIgdbWikidataResearchReportJsonExport(ContractModel):
    """Operation-specific outer wrapper; the public report schema stays unchanged."""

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


def _invalid_export(message: str) -> ResearchReportPipelineError:
    return ResearchReportPipelineError(message, kind="invalid_export")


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


def _render_outer_markdown(
    binding: G11cSelectionBinding,
    coverage: G11cSourceCoverage,
    groups: tuple[G11cConflictGroup, ...],
    nested_markdown: str,
) -> str:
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


def selected_igdb_wikidata_research_report_run_data(
    request: SelectedIgdbWikidataResearchReportRequest,
    result: SelectedIgdbWikidataResearchReportResult,
) -> dict[str, Any]:
    """Validate selection/source/conflict/two-call parity before publication."""

    report = validated_research_report_export(result.report_result)
    binding = result.selection_binding
    if (
        binding.selected_match_id != request.selected_match_id
        or binding.selected_title != request.selected_title
        or binding.match_classification != request.match_classification
        or binding.aggregation_revision != request.aggregation_revision
        or binding.selection_revision != request.selection_revision
    ):
        raise _invalid_export("The G11C selection binding does not match the request.")
    research_object = report.research_object
    if (
        research_object.title != request.selected_title
        or research_object.canonical_source != "Provider-neutral selected game identity"
        or research_object.canonical_source_id != request.selected_match_id
        or research_object.revision != request.selection_revision
        or str(research_object.canonical_url)
        != f"https://www.wikidata.org/wiki/{request.wikidata_member.provider_record_id}"
    ):
        raise _invalid_export("The G11C provider-neutral research object is invalid.")
    source_types = tuple(source.source_type for source in report.source_records)
    expected_types = {
        "combined": ("igdb_game_profile", "wikidata_game_profile"),
        "igdb_partial": ("igdb_game_profile",),
        "wikidata_partial": ("wikidata_game_profile",),
    }[result.source_coverage.publication_mode]
    if source_types != expected_types:
        raise _invalid_export("The G11C source-record order or coverage is invalid.")
    if any(
        source.research_object_id != research_object.research_object_id
        or source.research_object_revision != research_object.revision
        for source in report.source_records
    ):
        raise _invalid_export("A G11C source record is bound to another object.")
    coverage_ids = tuple(
        item.source_id
        for item in result.source_coverage.sources
        if item.status == "collected"
    )
    if coverage_ids != tuple(source.source_id for source in report.source_records):
        raise _invalid_export("The G11C source coverage does not match the report.")

    facts_by_group: dict[str, list[Any]] = {}
    for fact in report.structured_facts:
        if fact.conflict_group is not None:
            facts_by_group.setdefault(fact.conflict_group, []).append(fact)
    if set(facts_by_group) != {
        group.conflict_group_id for group in result.conflict_groups
    }:
        raise _invalid_export("The G11C conflict group expansion is invalid.")
    for group in result.conflict_groups:
        facts = facts_by_group[group.conflict_group_id]
        if len(facts) != 2:
            raise _invalid_export("A G11C conflict group must tag exactly two facts.")
        observed = {
            (observation.source_id, observation.locator)
            for observation in group.observations
        }
        references = {
            (reference.source_id, reference.locator)
            for fact in facts
            for reference in fact.source_references
        }
        if not observed.issubset(references):
            raise _invalid_export("A G11C conflict locator is not fact-authoritative.")
    metadata = report.provider_metadata
    if (
        metadata.provider != "openai"
        or metadata.mode != "online"
        or metadata.provider_call_count != 2
        or metadata.extractor_prompt_version
        != "openai-research-selected-igdb-wikidata-profile-fact-extractor-v1"
    ):
        raise _invalid_export("The G11C report did not use the exact two-call path.")

    markdown = _render_outer_markdown(
        binding,
        result.source_coverage,
        result.conflict_groups,
        result.report_result.markdown,
    )
    export = SelectedIgdbWikidataResearchReportJsonExport(
        selection_binding=binding,
        source_coverage=result.source_coverage,
        conflict_groups=result.conflict_groups,
        report=report,
        markdown=markdown,
    )
    return {
        "operation": "research_report_igdb_wikidata_game_profile_run",
        "rendered_markdown": markdown,
        "json_export": export.model_dump(mode="json"),
        "run_metadata": research_report_run_metadata(report),
    }
