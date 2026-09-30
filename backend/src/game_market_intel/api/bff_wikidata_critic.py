"""Strict unqualified Wikidata cross-ID hints; never title-based admission."""

from __future__ import annotations

from typing import Any


def opencritic_id(payload: dict[str, Any], qid: str) -> str | None:
    entities = payload.get("entities")
    entity = entities.get(qid, {}) if type(entities) is dict else {}
    claims = entity.get("claims", {}) if type(entity) is dict else {}
    rows = claims.get("P2864", []) if type(claims) is dict else []
    if type(rows) is not list or len(rows) > 64:
        return None
    normal: set[str] = set()
    preferred: set[str] = set()
    for row in rows:
        if (
            type(row) is not dict
            or type(row.get("rank")) is not str
            or row["rank"] not in {"normal", "preferred", "deprecated"}
        ):
            return None
        if row["rank"] == "deprecated":
            continue
        snak = row.get("mainsnak")
        if (
            row.get("type") != "statement"
            or row.get("qualifiers")
            or type(snak) is not dict
            or snak.get("property") != "P2864"
            or snak.get("datatype") != "external-id"
            or snak.get("snaktype") != "value"
        ):
            return None
        value = snak.get("datavalue")
        if type(value) is not dict or value.get("type") != "string":
            return None
        identity = value.get("value")
        if (
            type(identity) is not str
            or not 1 <= len(identity) <= 10
            or not identity.isascii()
            or not identity.isdecimal()
            or identity.startswith("0")
            or int(identity) > 2_147_483_647
        ):
            return None
        (preferred if row["rank"] == "preferred" else normal).add(identity)
    selected = preferred or normal
    return next(iter(selected)) if len(selected) == 1 else None
