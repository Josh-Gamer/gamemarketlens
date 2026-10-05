"""Reader attribution for explicit edition/base research; no inferred product prices."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from game_market_intel.research_reports.joint_contract import JointSection
    from game_market_intel.research_reports.joint_report import JointReportExport


def edition_base_note(value: JointReportExport, section: JointSection) -> str | None:
    scope = value.descriptor.scope
    base = scope.edition_base
    if base is None:
        return None
    if (
        section.section_id == "pricing_and_promotions"
        and scope.base_for("itad") is not None
        and value.pricing is not None
    ):
        if value.steam_purchase is not None:
            from game_market_intel.publication.steam_purchase import purchase_text

            return purchase_text("edition_price_scope").format(base=base.title)
        return (
            f"Prices below are for the base game {base.title}. "
            f"No verified price for {value.report.research_object.title} is available."
        )
    if section.section_id != "executive_summary" and not any(
        fact.fact_id in section.fact_ids
        and (
            scope.base_for(fact.stream) is not None
            or fact.stream == "igdb"
            and fact.locator.startswith("/edition_base/")
        )
        for fact in value.report.structured_facts
    ):
        return None
    return (
        f"Selected edition: {value.report.research_object.title}. "
        f"Verified base game: {base.title}. This chapter includes base-game evidence; "
        "it does not establish edition-exclusive features or prices."
    )
