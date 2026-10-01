"""Readable date context, matched exactly to the saved deterministic fact."""

from __future__ import annotations

from game_market_intel.research_reports.joint_contract import JointFact
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.research_reports.joint_wikidata_context import (
    PROPERTY_LABELS,
    contextual_statement,
)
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


def date_text(value: WikidataTimeValue) -> str:
    precision = PRECISIONS.get(value.precision, f"source precision {value.precision}")
    result = f"{value.display} ({precision} precision)"
    if value.calendarmodel != "http://www.wikidata.org/entity/Q1985727":
        result += f"; source calendar: {value.calendarmodel}"
    if value.before or value.after or value.timezone:
        result += (
            f"; source uncertainty before/after: {value.before}/{value.after}; "
            f"source timezone: {value.timezone}"
        )
    return result


def qualifier_text(snak: WikidataContextSnak) -> str:
    label = PROPERTY_LABELS.get(snak.property_id, snak.property_id)
    value = snak.value
    if snak.snaktype == "somevalue":
        text = "Unknown value"
    elif snak.snaktype == "novalue":
        text = "Explicitly no value"
    elif isinstance(value, WikidataItemValue):
        text = value.label or f"Unresolved item {value.qid}"
    elif isinstance(value, WikidataTimeValue):
        text = date_text(value)
    elif isinstance(value, WikidataMonolingualTextValue):
        text = f"{value.text} ({value.language})"
    else:
        text = str(value)
    return f"{label}: {text}"


def publication_dates(value: JointReportExport, fact: JointFact) -> str | None:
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
        qualifiers = "; ".join(qualifier_text(snak) for snak in row.qualifiers)
        lines.append(
            "Publication date: "
            + qualifier_text(row.mainsnak).removeprefix("P577: ")
            + ("; " + qualifiers if qualifiers else "; conditions not retained")
            + ("; preferred statement" if row.rank == "preferred" else "")
            + (
                f"; {len(row.references)} listed reference(s)."
                if row.references
                else "; no reference retained."
            )
        )
    if not rows:
        lines = [
            "Publication date: "
            + date_text(row)
            + "; date-specific platforms, places and references not retained."
            for row in projection.publication_dates
        ]
    return "\n".join((*lines, DATE_NOTE))
