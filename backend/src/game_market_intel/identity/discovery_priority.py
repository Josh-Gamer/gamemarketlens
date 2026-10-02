"""Deterministic discovery priority; provider identities still require verification."""

from __future__ import annotations

import re

from game_market_intel.identity.game_match_models import (
    GameIdentityMatch,
    ProviderIdentityRecord,
)
from game_market_intel.identity.models import (
    IgdbIdIdentityRequest,
    NameIdentityRequest,
)
from game_market_intel.identity.name_normalization import discovery_search_name
from game_market_intel.identity.wikidata import WikidataMatchEnrichment
from game_market_intel.identity.wikidata_models import WikidataIdentityResolveData


def normalized_name(value: str) -> str:
    return discovery_search_name(value).casefold()


def source_identity_request(
    request: NameIdentityRequest,
    data: WikidataIdentityResolveData,
    enrichments: tuple[WikidataMatchEnrichment, ...],
) -> IgdbIdIdentityRequest | None:
    """Use one explicit source identifier, never an inferred title-to-ID mapping."""
    query = normalized_name(request.game_name)
    by_qid = {item.wikidata_id: item for item in enrichments}
    exact = {
        candidate.wikidata_id
        for candidate in data.candidates
        if query
        in {
            normalized_name(title)
            for title in (
                candidate.display_title,
                *(
                    by_qid[candidate.wikidata_id].titles
                    if candidate.wikidata_id in by_qid
                    else ()
                ),
            )
        }
    }
    # Narrow a discovery request to a verified game, not every same-name entity.
    # Other homonyms remain visible; this does not select or merge their records.
    games = [
        by_qid[qid]
        for qid in exact
        if qid in by_qid
        and by_qid[qid].is_video_game
        and by_qid[qid].entity_class == "video game"
    ]
    if len(games) != 1:
        return None
    identifiers = set(games[0].igdb_game_ids)
    if len(identifiers) != 1:
        return None
    identifier = next(iter(identifiers))
    if re.fullmatch(r"[1-9][0-9]{0,17}", identifier) is None:
        return None
    return IgdbIdIdentityRequest(mode="igdb_id", igdb_id=int(identifier))


def match_priority(
    query: str, match: GameIdentityMatch, members: list[ProviderIdentityRecord]
) -> tuple[int, int]:
    """An exact edition/update query outranks a merely similar base-game title."""
    needle = normalized_name(query)
    titles = {
        normalized_name(title)
        for member in members
        for title in (member.display_title, *member.aliases, *member.localized_titles)
    }
    relevance = min(
        (
            0
            if title == needle
            else 1
            if title.startswith(needle)
            else 2
            if needle in title
            else 3
            for title in titles
        ),
        default=3,
    )
    base_game = any(
        member.entity_class in {"main/base game", "video game"}
        and member.provider_relation_context.parent_game is None
        and member.provider_relation_context.version_parent is None
        for member in members
    )
    update = all(member.entity_class == "update" for member in members)
    kind = (
        0
        if base_game
        else 1
        if match.game_likeness == "likely_game" and not update
        else 2
        if update
        else 3
    )
    return relevance, kind
