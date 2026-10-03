"""Retain bounded statement-local Wikidata context without fetching its references."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import replace
from typing import Any, Literal, cast

from game_market_intel.sources import wikidata_game_profile as wd

# Closed metadata vocabulary; a reference URL is provenance, not another collection.
CONTEXT_TYPES = {
    "P17": "wikibase-item",
    "P291": "wikibase-item",
    "P400": "wikibase-item",
    "P3831": "wikibase-item",
    "P407": "wikibase-item",
    "P437": "wikibase-item",
    "P518": "wikibase-item",
    "P155": "wikibase-item",
    "P156": "wikibase-item",
    "P248": "wikibase-item",
    "P143": "wikibase-item",
    "P580": "time",
    "P582": "time",
    "P585": "time",
    "P813": "time",
    "P854": "url",
    "P4656": "url",
    "P1545": "string",
    "P1733": "external-id",
    "P9043": "external-id",
}
CONTEXT_CAP = 48
GROUP_CAP = 12
REFERENCE_CAP = 4
CONTEXT_BYTES = 12_000


def _event(
    events: list[wd.WikidataProjectionLimitationEvent], code: str, property_id: str
) -> None:
    event = wd.WikidataProjectionLimitationEvent(
        code,
        "Some statement context was omitted by the declared support or size boundary.",
        property_id,
    )
    if event not in events:
        events.append(event)


def _snak(raw: Any, property_id: str, datatype: str) -> wd.WikidataContextSnak:
    snak = wd._mapping(raw)
    if (
        not set(snak).issubset(
            {"snaktype", "property", "hash", "datatype", "datavalue"}
        )
        or snak.get("property") != property_id
        or snak.get("datatype") != datatype
    ):
        raise wd.WikidataGameProfileProjectionError
    kind = snak.get("snaktype")
    if type(kind) is not str:
        raise wd.WikidataGameProfileProjectionError
    if kind in {"somevalue", "novalue"}:
        if "datavalue" in snak:
            raise wd.WikidataGameProfileProjectionError
        return wd.WikidataContextSnak(
            property_id, cast(Literal["somevalue", "novalue"], kind), datatype, None
        )
    if kind != "value":
        raise wd.WikidataGameProfileProjectionError
    data = wd._mapping(snak.get("datavalue"))
    if set(data) != {"type", "value"}:
        raise wd.WikidataGameProfileProjectionError
    rows = ((data, "normal"),)
    value: (
        wd.WikidataItemValue
        | wd.WikidataTimeValue
        | wd.WikidataMonolingualTextValue
        | str
    )
    if datatype == "wikibase-item":
        value = wd._item_values(rows)[0]
    elif datatype == "time":
        value = wd._time_values(rows)[0]
    elif datatype == "monolingualtext":
        value = wd._monolingual_values(rows)[0]
    elif datatype in {"url", "external-id"}:
        value = wd._string_values(
            rows, kind=cast(Literal["url", "external-id"], datatype)
        )[0]
    elif datatype == "string" and data["type"] == "string":
        value = wd._safe_text(data["value"], maximum_scalars=200, maximum_bytes=800)
    else:
        raise wd.WikidataGameProfileProjectionError
    return wd.WikidataContextSnak(property_id, "value", datatype, value)


def _group(
    raw: Any,
    owner: str,
    events: list[wd.WikidataProjectionLimitationEvent],
) -> tuple[wd.WikidataContextSnak, ...]:
    retained: list[wd.WikidataContextSnak] = []
    for prop, values in wd._mapping(raw).items():
        datatype = CONTEXT_TYPES.get(prop)
        if datatype is None:
            _event(events, "statement_context_unsupported_property", owner)
            continue
        for value in wd._sequence(values, wd.WIKIDATA_CLAIM_RECEIVE_CAP):
            if len(retained) == GROUP_CAP:
                _event(events, "statement_context_group_bound", owner)
                continue
            try:
                retained.append(_snak(value, prop, datatype))
            except (wd.WikidataGameProfileProjectionError, TypeError):
                _event(events, "statement_context_value_invalid", owner)
    return tuple(retained)


def _optional_id(raw: Any) -> str | None:
    return (
        None
        if raw is None
        else wd._safe_text(raw, maximum_scalars=200, maximum_bytes=800)
    )


def retain_statement_contexts(
    projection: wd.WikidataGameProfileProjectionV1,
    claims: Mapping[str, Any],
    events: list[wd.WikidataProjectionLimitationEvent],
) -> wd.WikidataGameProfileProjectionV1:
    """Use the same best-rank statements and preserve whole typed context rows."""
    original_events = tuple(events)
    events[:] = [
        event
        for event in events
        if event.code != "qualifiers_references_not_interpreted"
    ]
    rows: list[wd.WikidataStatementContext] = []
    base_bytes = len(wd._canonical_projection_text(projection).encode("utf-8"))
    budget = max(
        0,
        min(CONTEXT_BYTES, wd.WIKIDATA_GAME_PROFILE_CONTENT_BYTES - base_bytes - 2000),
    )
    used = 0
    # Publication and exact identity pairs get first call on the same budget.
    properties = (
        "P577",
        "P5794",
        *(p for p in wd._PROPERTY_TYPES if p not in {"P577", "P5794"}),
    )
    for prop in properties:
        statements = wd._ranked_statements(
            claims,
            prop,
            [],
            interpreted_qualifier_properties=frozenset({"P9043"})
            if prop == "P5794"
            else frozenset(),
        )
        for statement in statements:
            if (
                prop != "P5794"
                and not statement.get("qualifiers")
                and not statement.get("references")
            ):
                continue
            if len(rows) == CONTEXT_CAP:
                _event(events, "statement_context_count_bound", prop)
                continue
            try:
                qualifiers = _group(statement.get("qualifiers", {}), prop, events)
                references: list[wd.WikidataStatementReference] = []
                received = wd._sequence(
                    statement.get("references", []), wd.WIKIDATA_CLAIM_RECEIVE_CAP
                )
                if len(received) > REFERENCE_CAP:
                    _event(events, "statement_context_reference_bound", prop)
                for raw in received[:REFERENCE_CAP]:
                    reference = wd._mapping(raw)
                    snaks = _group(reference.get("snaks", {}), prop, events)
                    if snaks:
                        references.append(
                            wd.WikidataStatementReference(
                                _optional_id(reference.get("hash")), snaks
                            )
                        )
                row = wd.WikidataStatementContext(
                    _optional_id(statement.get("id")),
                    cast(Literal["preferred", "normal"], statement["rank"]),
                    _snak(statement["mainsnak"], prop, wd._PROPERTY_TYPES[prop]),
                    qualifiers,
                    tuple(references),
                )
                size = len(
                    json.dumps(row.canonical_dict(), ensure_ascii=False).encode("utf-8")
                )
                if used + size > budget:
                    _event(events, "statement_context_content_bound", prop)
                    continue
                rows.append(row)
                used += size
            except wd.WikidataGameProfileProjectionError:
                _event(events, "statement_context_value_invalid", prop)
    result = replace(
        projection,
        statement_contexts=tuple(rows),
        projection_limitations=tuple(event.canonical_dict() for event in events),
    )
    if len(wd._canonical_projection_text(result).encode("utf-8")) > (
        wd.WIKIDATA_GAME_PROFILE_CONTENT_BYTES
    ):
        # Optional context cannot displace an otherwise valid primary projection.
        # The original qualifier/reference omission disclosures remain accurate.
        events[:] = original_events
        return projection
    return result


def context_snaks(
    rows: tuple[wd.WikidataStatementContext, ...],
) -> tuple[wd.WikidataContextSnak, ...]:
    return tuple(
        snak
        for row in rows
        for snak in (
            row.mainsnak,
            *row.qualifiers,
            *(snak for reference in row.references for snak in reference.snaks),
        )
    )


def label_contexts(
    rows: tuple[wd.WikidataStatementContext, ...] | None,
    labels: Mapping[str, tuple[str, str]],
) -> tuple[wd.WikidataStatementContext, ...] | None:
    def label(snak: wd.WikidataContextSnak) -> wd.WikidataContextSnak:
        if isinstance(snak.value, wd.WikidataItemValue):
            return replace(
                snak, value=wd._replace_item_labels((snak.value,), labels)[0]
            )
        return snak

    if rows is None:
        return None
    return tuple(
        replace(
            row,
            mainsnak=label(row.mainsnak),
            qualifiers=tuple(label(snak) for snak in row.qualifiers),
            references=tuple(
                replace(reference, snaks=tuple(label(snak) for snak in reference.snaks))
                for reference in row.references
            ),
        )
        for row in rows
    )
