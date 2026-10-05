"""Use complete statement-local numeric-ID/URL pairs without erasing alternatives."""

from __future__ import annotations

import re

from game_market_intel.sources.wikidata_game_profile import (
    WikidataGameProfileProjectionV1,
)

IgdbPair = tuple[str, str]


def qualified_igdb_pairs(
    projection: WikidataGameProfileProjectionV1,
) -> tuple[IgdbPair, ...]:
    """Reject partial, qualified, or non-injective mappings atomically."""
    ids = set(projection.igdb_game_ids)
    if not 1 < len(ids) <= 12 or any(
        event.get("property_id") in {"P5794", "P9043"}
        for event in projection.projection_limitations
    ):
        return ()
    pairs: set[IgdbPair] = set()
    for row in projection.statement_contexts or ():
        if row.mainsnak.property_id != "P5794":
            continue
        slug = row.mainsnak.value
        if (
            row.mainsnak.snaktype != "value"
            or not isinstance(slug, str)
            or re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,198}[a-z0-9])?", slug) is None
            or len(row.qualifiers) != 1
        ):
            return ()
        qualifier = row.qualifiers[0]
        identity = qualifier.value
        if (
            qualifier.property_id != "P9043"
            or qualifier.snaktype != "value"
            or not isinstance(identity, str)
            or re.fullmatch(r"[1-9][0-9]{0,5}", identity) is None
        ):
            return ()
        pairs.add((identity, "https://www.igdb.com/games/" + slug))
    if (
        {identity for identity, _ in pairs} != ids
        or len(pairs) != len(ids)
        or len({url for _, url in pairs}) != len(pairs)
    ):
        return ()
    return tuple(sorted(pairs))


def primary_igdb_pair(
    projection: WikidataGameProfileProjectionV1, english_label: object
) -> IgdbPair | None:
    """Choose an exact source pair; fresh IGDB URL/type checks still prove identity."""
    if (
        not isinstance(english_label, str)
        or re.fullmatch(r"[A-Za-z0-9]+(?:[ :\-]+[A-Za-z0-9]+)*", english_label) is None
    ):
        return None
    # A subtitle colon is a slug separator, not a version or identity boundary.
    # Keep every word and digit; never remove edition suffixes or invent a URL.
    slug = re.sub(r"[ :\-]+", "-", english_label.lower())
    url = "https://www.igdb.com/games/" + slug
    return next(
        (pair for pair in qualified_igdb_pairs(projection) if pair[1] == url), None
    )


def exact_igdb_link(
    ids: tuple[str, ...], pair: IgdbPair | None, identity: str, url: str
) -> bool:
    """Keep the singleton rule; multiple IDs require the exact statement URL too."""
    return ids == (identity,) or (
        len(ids) > 1 and pair == (identity, url.removesuffix("/"))
    )
