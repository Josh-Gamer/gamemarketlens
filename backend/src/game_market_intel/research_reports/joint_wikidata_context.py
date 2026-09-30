"""Readable statement-local context for the existing bounded joint metadata facts."""

from __future__ import annotations

from game_market_intel.sources.wikidata_game_profile import (
    WikidataContextSnak,
    WikidataGameProfileProjectionV1,
    WikidataItemValue,
    WikidataMonolingualTextValue,
    WikidataTimeValue,
)

OWNER_PROPERTIES = {
    "wikidata.publication": {"P577"},
    "wikidata.organizations": {"P178", "P123"},
    "wikidata.platforms": {"P400"},
    "wikidata.taxonomy_series": {"P136", "P179"},
    "wikidata.game_modes": {"P404"},
}
PROPERTY_LABELS = {
    "P17": "country",
    "P291": "publication place",
    "P400": "platform",
    "P3831": "role",
    "P407": "language",
    "P437": "format",
    "P518": "applies to",
    "P155": "follows",
    "P156": "followed by",
    "P248": "stated in",
    "P143": "imported from",
    "P580": "start",
    "P582": "end",
    "P585": "point in time",
    "P813": "retrieved",
    "P854": "reference URL",
    "P4656": "import URL",
    "P1545": "series ordinal",
    "P1733": "Steam AppID",
    "P9043": "IGDB numeric ID",
}


def _value(snak: WikidataContextSnak) -> str:
    if snak.snaktype == "somevalue":
        return "unknown value (somevalue)"
    if snak.snaktype == "novalue":
        return "explicit no value (novalue)"
    value = snak.value
    if isinstance(value, WikidataItemValue):
        return f"{value.label} ({value.qid})" if value.label else value.qid
    if isinstance(value, WikidataTimeValue):
        return f"{value.display} (precision {value.precision})"
    if isinstance(value, WikidataMonolingualTextValue):
        return f"{value.text} ({value.language})"
    return str(value)


def _snak_text(snak: WikidataContextSnak) -> str:
    name = PROPERTY_LABELS.get(snak.property_id, snak.property_id)
    return f"{name} [{snak.property_id}]: {_value(snak)}"


def contextual_statement(
    owner: str, statement: str, projection: WikidataGameProfileProjectionV1
) -> str:
    properties = OWNER_PROPERTIES.get(owner, set())
    rows = tuple(
        row
        for row in projection.statement_contexts or ()
        if row.mainsnak.property_id in properties
    )
    if not rows:
        return statement
    parts = [
        statement,
        "Wikidata statement context (references were not independently fetched):",
    ]
    for index, row in enumerate(rows):
        qualifiers = "; ".join(_snak_text(snak) for snak in row.qualifiers)
        references = " | ".join(
            f"Reference {number}: "
            + "; ".join(_snak_text(snak) for snak in reference.snaks)
            for number, reference in enumerate(row.references, 1)
        )
        rendered = (
            f"{row.mainsnak.property_id} = {_value(row.mainsnak)}"
            f" [{row.rank}]; conditions: {qualifiers or 'none retained'};"
            f" {references or 'no reference retained'}."
        )
        if len(" ".join((*parts, rendered))) > 3700:
            parts.append(
                f"{len(rows) - index} further statement contexts are retained in "
                "the source projection; this fact display is bounded."
            )
            break
        parts.append(rendered)
    return " ".join(parts)
