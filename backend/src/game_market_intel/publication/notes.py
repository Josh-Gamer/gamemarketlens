"""Reader-facing limits from typed saved evidence; originals remain separate."""

from __future__ import annotations

from game_market_intel.research_reports.joint_contract import JointSection
from game_market_intel.research_reports.joint_report import JointReportExport


def reader_notes(value: JointReportExport, section: JointSection) -> tuple[str, ...]:
    if not section.limitation:
        return ()
    if section.section_id == "player_feedback_themes":
        facts = tuple(
            fact
            for fact in value.report.structured_facts
            if fact.stream == "steam_reviews" and fact.kind == "player_text"
        )
        if not facts:
            return ()
        cited = {key for claim in value.report.report_claims for key in claim.fact_ids}
        counts = []
        for language, label in (
            ("english", "English"),
            ("schinese", "Simplified Chinese"),
        ):
            for polarity in ("positive", "negative"):
                rows = tuple(
                    fact
                    for fact in facts
                    if fact.language == language and fact.polarity == polarity
                )
                counts.append(
                    f"{label} {polarity}: {len(rows)} retained, "
                    f"{sum(fact.fact_id in cited for fact in rows)} cited."
                )
        edition = value.descriptor.scope.steam_edition
        attribution: tuple[str, ...] = ()
        if edition:
            attribution = (
                f"Research subject: {value.report.research_object.title}. "
                f"Steam edition: {edition.title}. Store information, player reviews "
                "and prices describe this edition; available media reviews describe "
                "the selected game.",
            )
        return (
            *attribution,
            "This is a small, selected Steam review sample, not an overall approval "
            "rate or a representative player survey.",
            *counts,
            "Only the first page of each language and rating group is considered: "
            "up to 20 reviews received and 4 retained per group. Missing groups do "
            "not mean that no players hold that view.",
            "Review language does not establish a player's nationality or market. "
            "Selected quotations may omit other retained views.",
        )
    if section.section_id == "professional_critic_evaluation" and value.critic_evidence:
        p = value.critic_evidence.projection
        return (
            f"Media review sample: {p.returned_review_count} received, "
            f"{p.excluded_review_count} excluded, {len(p.reviews)} retained.",
            "The first 10 rows of each score-ordered page are inspected. Up to 5 "
            "reviews per score group and 10 outlets are retained; up to 3 excerpts "
            "per group are selected.",
            "Higher and lower groups describe score order, not positive and negative "
            "sentiment. Media reviews across platforms do not establish player "
            "satisfaction or sales.",
            "Average scores use a 100-point scale; recommendations use a percentage. "
            "Their denominators are unknown, and the listed review count cannot "
            "substitute for them.",
            f"Source update: {p.provider_updated_at or 'Unknown'}.",
        )
    return ()
