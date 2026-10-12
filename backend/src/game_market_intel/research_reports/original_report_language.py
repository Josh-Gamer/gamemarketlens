"""Reuse only language provenance already present in saved reader evidence."""

from __future__ import annotations

from typing import TYPE_CHECKING

from game_market_intel.research_reports.report_language import (
    ReportLanguage,
    translation_sources,
)

if TYPE_CHECKING:
    from game_market_intel.research_reports.joint_report import JointReportExport


def source_matches_language(source: str | None, language: ReportLanguage) -> bool:
    """Match only explicit language/script metadata, never the displayed prose."""
    aliases = {
        "en": {"en", "en-us", "en-gb", "english"},
        "zh-CN": {"zh-cn", "zh-hans", "schinese"},
        "zh-TW": {"zh-tw", "zh-hant", "tchinese"},
    }
    return source is not None and source.casefold() in aliases[language]


def matching_language_units(
    value: JointReportExport, language: ReportLanguage
) -> frozenset[str]:
    """Select only exact saved-language provenance; unknown prose stays unknown.

    The initial display choice does not describe the source language. Inference
    prose without language provenance also remains unknown, even if it looks
    English. Typed numbers, dates and application labels need no model request.
    """
    facts = {row.fact_id: row for row in value.report.structured_facts}
    units = translation_sources(
        value.report.structured_facts,
        value.report.report_claims,
        value.critic_evidence,
    )
    matching: set[str] = set()
    for unit in units:
        fact = facts.get(unit.unit_id)
        if fact is None:
            continue
        provenance = fact.language
        if fact.kind == "critic_entry":
            evidence = value.critic_evidence
            review = (
                next(
                    (
                        row
                        for index, row in enumerate(evidence.projection.reviews)
                        if fact.locator == f"/reviews/{index}"
                    ),
                    None,
                )
                if evidence is not None
                else None
            )
            provenance = review.language if review is not None else None
        if source_matches_language(provenance, language):
            matching.add(unit.unit_id)
    return frozenset(matching)


def original_has_language(value: JointReportExport, language: ReportLanguage) -> bool:
    """A complete original version requires provenance for every reader unit."""
    matching = matching_language_units(value, language)
    return all(
        unit.unit_id in matching
        for unit in translation_sources(
            value.report.structured_facts,
            value.report.report_claims,
            value.critic_evidence,
        )
    )
