"""Readable date context, matched exactly to the saved deterministic fact."""

from __future__ import annotations

from game_market_intel.publication.copy import publication_text
from game_market_intel.research_reports.joint_contract import JointFact
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.joint_wikidata_context import (
    PROPERTY_LABELS,
    contextual_statement,
)
from game_market_intel.research_reports.report_language import ReportLanguage
from game_market_intel.sources.wikidata_game_profile import (
    WikidataContextSnak,
    WikidataItemValue,
    WikidataMonolingualTextValue,
    WikidataTimeValue,
)

PRECISIONS = {9: "year", 10: "month", 11: "day", 12: "hour", 13: "minute", 14: "second"}
DATE_NOTE = (
    "Dates and conditions are recorded by Wikidata, not independently verified. "
    "References listed by Wikidata were not independently opened. "
    "Exact saved wording and source metadata remain in the evidence appendix."
)


def date_text(
    value: WikidataTimeValue, *, language: ReportLanguage | None = None
) -> str:
    precision = (
        publication_text(language, PRECISIONS[value.precision])
        if value.precision in PRECISIONS
        else publication_text(
            language, "source precision {precision}", precision=str(value.precision)
        )
    )
    result = publication_text(
        language,
        "{date} ({precision} precision)",
        date=value.display,
        precision=precision,
    )
    if value.calendarmodel != "http://www.wikidata.org/entity/Q1985727":
        result += publication_text(
            language, "; source calendar: {calendar}", calendar=value.calendarmodel
        )
    if value.before or value.after or value.timezone:
        result += publication_text(
            language,
            "; source uncertainty before/after: {before}/{after}; "
            "source timezone: {zone}",
            before=str(value.before),
            after=str(value.after),
            zone=str(value.timezone),
        )
    return result


def qualifier_text(
    snak: WikidataContextSnak, *, language: ReportLanguage | None = None
) -> str:
    label = (
        publication_text(language, PROPERTY_LABELS[snak.property_id])
        if snak.property_id in PROPERTY_LABELS
        else snak.property_id
    )
    value = snak.value
    if snak.snaktype == "somevalue":
        text = publication_text(language, "Unknown value")
    elif snak.snaktype == "novalue":
        text = publication_text(language, "Explicitly no value")
    elif isinstance(value, WikidataItemValue):
        text = value.label or publication_text(
            language, "Unresolved item {qid}", qid=value.qid
        )
    elif isinstance(value, WikidataTimeValue):
        text = date_text(value, language=language)
    elif isinstance(value, WikidataMonolingualTextValue):
        text = f"{value.text} ({value.language})"
    else:
        text = str(value)
    return f"{label}: {text}"


def publication_dates(
    value: JointReportExport, fact: JointFact, *, language: ReportLanguage | None = None
) -> str | None:
    projection = value.wikidata_projection
    if fact.stream != "wikidata" or fact.kind != "metadata" or projection is None:
        return None
    if not projection.publication_dates:
        return None
    original = (
        "Wikidata publication date values are "
        + ", ".join(row.display for row in projection.publication_dates)
        + "."
    )
    expected = contextual_statement("wikidata.publication", original, projection)
    locator = "json:wikidata_game_profile_source_v1#" + (
        "/statement_contexts" if expected != original else "/publication_dates"
    )
    # Exact equality establishes ownership; never infer it from a prose prefix,
    # row order, similar date, or the shared statement_contexts locator.
    if fact.locator != locator or fact.statement != expected:
        return None
    rows = tuple(
        row
        for row in projection.statement_contexts or ()
        if row.mainsnak.property_id == "P577"
    )
    lines = []
    for row in rows:
        qualifiers = "; ".join(
            qualifier_text(snak, language=language) for snak in row.qualifiers
        )
        lines.append(
            publication_text(language, "Publication date: ")
            + qualifier_text(row.mainsnak, language=language).removeprefix("P577: ")
            + (
                "; " + qualifiers
                if qualifiers
                else publication_text(language, "; conditions not retained")
            )
            + (
                publication_text(language, "; preferred statement")
                if row.rank == "preferred"
                else ""
            )
            + (
                publication_text(
                    language,
                    "; {count} listed reference(s).",
                    count=str(len(row.references)),
                )
                if row.references
                else publication_text(language, "; no reference retained.")
            )
        )
    if not rows:
        lines = [
            publication_text(language, "Publication date: ")
            + date_text(row, language=language)
            + publication_text(
                language,
                "; date-specific platforms, places and references not retained.",
            )
            for row in projection.publication_dates
        ]
    return "\n".join((*lines, publication_text(language, DATE_NOTE)))
