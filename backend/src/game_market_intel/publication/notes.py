"""Reader-facing limits from typed saved evidence; originals remain separate."""

from __future__ import annotations

from game_market_intel.publication.copy import publication_text
from game_market_intel.publication.dates import reader_note_timestamps, reader_timestamp
from game_market_intel.publication.guidance import localized_guidance
from game_market_intel.publication.guidance_copy import guidance_text
from game_market_intel.research_reports.joint_contract import JointSection
from game_market_intel.research_reports.joint_report import JointReportExport


def reader_notes(
    value: JointReportExport, section: JointSection, *, cited_base_gap: bool = False
) -> tuple[str, ...]:
    if not section.limitation:
        return ()
    report_language = value.reader_language or (
        value.presentation.language if value.presentation else None
    )

    def copy(english: str, **values: str) -> str:
        return publication_text(report_language, english, **values)

    if section.section_id == "player_feedback_themes" and (
        facts := tuple(
            fact
            for fact in value.report.structured_facts
            if fact.stream == "steam_reviews" and fact.kind == "player_text"
        )
    ):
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
                    copy(
                        "{review_language} {polarity}: "
                        "{retained} retained, {cited} cited.",
                        review_language=copy(label),
                        polarity=copy(polarity),
                        retained=str(len(rows)),
                        cited=str(sum(fact.fact_id in cited for fact in rows)),
                    ),
                )
        edition = value.descriptor.scope.steam_edition
        attribution: tuple[str, ...] = ()
        if edition:
            attribution = (
                copy(
                    "Research subject: {title}. Steam edition: {edition}. "
                    "Store information, player reviews and prices describe this "
                    "edition; available media reviews describe the selected game.",
                    title=value.report.research_object.title,
                    edition=edition.title,
                ),
            )
        return (
            *attribution,
            copy(
                "This is a small, selected Steam review sample, not an overall "
                "approval rate or a representative player survey."
            ),
            *counts,
            copy(
                "Only the first page of each language and rating group is considered: "
                "up to 20 reviews received and 4 retained per group. Missing groups do "
                "not mean that no players hold that view."
            ),
            copy(
                "Review language does not establish a player's nationality or market. "
                "Selected quotations may omit other retained views."
            ),
        )
    if section.section_id == "professional_critic_evaluation" and value.critic_evidence:
        p = value.critic_evidence.projection
        return (
            copy(
                "Media review sample: {received} received, {excluded} excluded, "
                "{retained} retained.",
                received=str(p.returned_review_count),
                excluded=str(p.excluded_review_count),
                retained=str(len(p.reviews)),
            ),
            copy(
                "The first 10 rows of each score-ordered page are inspected. Up to 5 "
                "reviews per score group and 10 outlets are retained; up to 3 "
                "excerpts per group are selected."
            ),
            copy(
                "Higher and lower groups describe score order, not positive and "
                "negative sentiment. Media reviews across platforms do not "
                "establish player satisfaction or sales."
            ),
            copy(
                "Average scores use a 100-point scale; recommendations use a "
                "percentage. Their denominators are unknown, and the listed review "
                "count cannot substitute for them."
            ),
            copy(
                "Source update: {time}.",
                time=reader_timestamp(p.provider_updated_at)
                if p.provider_updated_at is not None
                else copy("Unknown"),
            ),
        )
    guidance = localized_guidance(value, section)
    if cited_base_gap and (
        not guidance
        or guidance == (guidance_text(report_language or "en", "unsupported"),)
    ):
        return (guidance_text(report_language or "en", "analysis_sources"),)
    if guidance:
        return guidance
    readable = reader_note_timestamps(section.limitation)
    return (readable,) if readable != section.limitation else ()
