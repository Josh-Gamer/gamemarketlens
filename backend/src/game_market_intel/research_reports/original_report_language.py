"""Reuse only language provenance already present in saved reader evidence."""

from __future__ import annotations

from typing import TYPE_CHECKING

from game_market_intel.research_reports.report_language import (
    ReportLanguage,
    translation_sources,
)

if TYPE_CHECKING:
    from game_market_intel.research_reports.joint_report import JointReportExport


def original_has_language(value: JointReportExport, language: ReportLanguage) -> bool:
    """Unknown or mixed prose is not a verified complete language version.

    The initial display choice does not describe the source language. Inference
    prose without language provenance also remains unknown, even if it looks
    English. Typed numbers, dates and application labels need no model request.
    """
    aliases = {
        "en": {"en", "en-us", "en-gb", "english"},
        "zh-CN": {"zh-cn", "zh-hans", "schinese"},
        "zh-TW": {"zh-tw", "zh-hant", "tchinese"},
    }
    facts = {row.fact_id: row for row in value.report.structured_facts}
    units = translation_sources(
        value.report.structured_facts,
        value.report.report_claims,
        value.critic_evidence,
    )
    for unit in units:
        fact = facts.get(unit.unit_id)
        if fact is None:
            return False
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
        if provenance is None or provenance.casefold() not in aliases[language]:
            return False
    return True
