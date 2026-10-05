"""Local reviewed-title retrieval; every returned candidate still comes from IGDB."""

from __future__ import annotations

from game_market_intel.identity import publisher_title_queries
from game_market_intel.identity.models import IgdbIdIdentityRequest, NameIdentityRequest
from game_market_intel.identity.name_normalization import discovery_search_name


def reviewed_title_key(value: str) -> str:
    """Ignore presentation punctuation without dropping letters, digits or Delta."""
    text = discovery_search_name(value).casefold()
    separators = " :：'’‘＇\"“”-‐‑–—"
    result: list[str] = []
    for index, char in enumerate(text):
        if char not in separators:
            result.append(char)
        elif (
            0 < index < len(text) - 1
            and text[index - 1].isdecimal()
            and text[index + 1].isdecimal()
        ):
            # Presentation removal must not collapse 1-2 or 1 2 into 12.
            result.append(char)
    return "".join(result)


def reviewed_title_request(
    request: NameIdentityRequest,
) -> IgdbIdIdentityRequest | None:
    """Retrieve one reviewed ID, never turn a catalog row into a provider record."""
    # A base-title alias cannot silently discard a separate edition hint.
    if request.release_or_edition is not None:
        return None
    key = reviewed_title_key(request.game_name)
    subjects = {
        (entry.igdb_id, entry.wikidata_id)
        for entry in publisher_title_queries.PUBLISHER_TITLE_ALIASES
        if key
        in {reviewed_title_key(entry.name), reviewed_title_key(entry.provider_query)}
    }
    # Regional synonyms for one subject are fine; conflicting subjects are not.
    if len(subjects) != 1:
        return None
    identifier, _ = next(iter(subjects))
    return IgdbIdIdentityRequest(mode="igdb_id", igdb_id=identifier)
