"""Reviewed regional names for discovery only; never source identity evidence."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PublisherTitleAlias:
    name: str
    language: str
    region: str
    source_url: str
    provider_query: str
    wikidata_id: str
    igdb_id: int
    verified_on: str


# IDs are reviewed retrieval hints, never a runtime identity binding.
# Exact local title lookup may query an ID; only verified live rows become candidates.
# New entries require official-name provenance and independent source-ID review.
PUBLISHER_TITLE_ALIASES = (
    PublisherTitleAlias(
        name="刺客信条：幻景",
        language="zh-CN",
        region="CN",
        source_url="https://zh-cn.ubisoft.com/acm/",
        provider_query="Assassin's Creed Mirage",
        wikidata_id="Q113675008",
        igdb_id=215060,
        verified_on="2026-10-05",
    ),
    PublisherTitleAlias(
        name="刺客教條：幻象",
        language="zh-TW",
        region="TW",
        source_url="https://www.ubisoft.com/zh-tw/game/assassins-creed/mirage",
        provider_query="Assassin's Creed Mirage",
        wikidata_id="Q113675008",
        igdb_id=215060,
        verified_on="2026-10-05",
    ),
)


def _query_key(value: str) -> str:
    return "".join(char for char in value if char not in " :：")


def publisher_title_query(normalized_name: str) -> str:
    """Replace only a complete reviewed name, with optional spaces/colon."""
    key = _query_key(normalized_name)
    queries = {
        entry.provider_query
        for entry in PUBLISHER_TITLE_ALIASES
        if _query_key(entry.name) == key
    }
    # Conflicting catalog names cannot pick a game or strip a version suffix.
    return next(iter(queries)) if len(queries) == 1 else normalized_name
