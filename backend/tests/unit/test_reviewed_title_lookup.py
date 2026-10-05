"""Reviewed local retrieval bypasses name recall, never live identity validation."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from typing import TYPE_CHECKING, cast

import pytest

from game_market_intel.identity import publisher_title_queries
from game_market_intel.identity.game_match_models import GameIdentityMatchResolveRequest
from game_market_intel.identity.game_matches import GameIdentityMatchService
from game_market_intel.identity.models import NameIdentityRequest
from game_market_intel.identity.reviewed_title_lookup import (
    reviewed_title_key,
    reviewed_title_request,
)
from game_market_intel.identity.service import IdentityResolverService
from game_market_intel.identity.wikidata import WikidataIdentityService

if TYPE_CHECKING:
    import test_game_identity as igdb
    import test_game_identity_matches as fixtures
    from test_discovery_priority import QueryTransport
else:
    from tests.unit import test_game_identity as igdb
    from tests.unit import test_game_identity_matches as fixtures
    from tests.unit.test_discovery_priority import QueryTransport


@pytest.mark.parametrize(
    "query",
    [
        "刺客信条：幻景",
        "刺客信条幻景",
        "刺客信条 幻景",
        "刺客教條：幻象",
        "刺客教條-幻象",
        "Assassin's Creed Mirage",
        "ASSASSIN’S CREED: MIRAGE",
        "Ａｓｓａｓｓｉｎ＇ｓ　Ｃｒｅｅｄ：Ｍｉｒａｇｅ",
    ],
)
@pytest.mark.parametrize("language", ["en", "zh-Hans", "zh-Hant"])
@pytest.mark.parametrize("igdb_only", [False, True])
def test_empty_name_index_does_not_hide_reviewed_native_record(
    query: str, language: str, igdb_only: bool
) -> None:
    transport = QueryTransport()
    transport.games_response = igdb._json_response(
        [igdb._game(215060, "Assassin's Creed Mirage")]
    )
    # Neither provider's name search supplies a candidate. Only the exact ID does.
    wiki = fixtures._FakeWikidataService(
        fixtures._wikidata_result(requested_language=language)
    )
    found = asyncio.run(
        GameIdentityMatchService(
            IdentityResolverService(transport, igdb._CREDENTIALS),
            cast(WikidataIdentityService, wiki),
            igdb_only=igdb_only,
        ).resolve(GameIdentityMatchResolveRequest(game_name=query, language=language))
    ).data
    assert len(transport.queries) == 1
    assert transport.queries[0].startswith("where id = 215060;")
    assert 'search "' not in transport.queries[0]
    assert transport.calls == ["token", "validate", "query", "revoke"]
    assert wiki.calls == (0 if igdb_only else 1)
    assert found.requested_name == query and found.requested_language == language
    assert len(found.matches) == len(found.provider_records) == 1
    assert found.provider_records[0].provider_record_id == 215060
    assert found.matches[0].match_classification == "single_source"
    assert found.matches[0].capabilities.identity_selectable
    assert not found.matches[0].capabilities.report_generation_ready
    assert found.metadata.agent_call_count == found.metadata.report_request_count == 0


@pytest.mark.parametrize("case", ["empty", "wrong_id", "multiple", "invalid_core"])
def test_catalog_never_manufactures_a_record_after_native_lookup_failure(
    case: str,
) -> None:
    transport = QueryTransport()
    row = igdb._game(1 if case == "wrong_id" else 215060)
    if case == "invalid_core":
        row["name"] = ""
    rows = [] if case == "empty" else [row]
    if case == "multiple":
        rows.append(igdb._game(2))
    transport.games_response = igdb._json_response(rows)
    wiki = fixtures._FakeWikidataService(fixtures._wikidata_result())
    found = asyncio.run(
        GameIdentityMatchService(
            IdentityResolverService(transport, igdb._CREDENTIALS),
            cast(WikidataIdentityService, wiki),
        ).resolve(GameIdentityMatchResolveRequest(game_name="刺客信条：幻景"))
    ).data
    assert len(transport.queries) == 1
    assert found.provider_records == ()
    assert found.matches == ()
    assert found.provider_statuses[1].status == (
        "empty" if case == "empty" else "failed"
    )
    assert transport.calls == ["token", "validate", "query", "revoke"]


@pytest.mark.parametrize(
    "query",
    [
        "幻景",
        "刺客信条",
        "刺客信条幻景2",
        "刺客信条幻景 豪华版",
        "Assassin's Creed Mirage Deluxe Edition",
        "Assassin's Creed Mirage: Valley of Memory",
        "Metal Gear Solid Δ: Snake Eater",
        "Synthetic Unknown",
    ],
)
def test_partial_version_or_unreviewed_name_cannot_pin_base_id(query: str) -> None:
    assert (
        reviewed_title_request(NameIdentityRequest(mode="name", game_name=query))
        is None
    )


def test_separate_edition_hint_is_not_dropped() -> None:
    assert (
        reviewed_title_request(
            NameIdentityRequest(
                mode="name", game_name="刺客信条幻景", release_or_edition="Deluxe"
            )
        )
        is None
    )


@pytest.mark.parametrize("same_igdb", [False, True])
def test_conflicting_catalog_subjects_fall_back_without_picking_one(
    monkeypatch: pytest.MonkeyPatch, same_igdb: bool
) -> None:
    original = publisher_title_queries.PUBLISHER_TITLE_ALIASES[0]
    conflict = replace(
        original, igdb_id=original.igdb_id if same_igdb else 1, wikidata_id="Q1"
    )
    monkeypatch.setattr(
        publisher_title_queries, "PUBLISHER_TITLE_ALIASES", (original, conflict)
    )
    assert (
        reviewed_title_request(
            NameIdentityRequest(mode="name", game_name=original.name)
        )
        is None
    )


def test_key_preserves_digits_delta_and_meaningful_symbols() -> None:
    assert reviewed_title_key("Metal Gear Solid Δ 3") != reviewed_title_key(
        "Metal Gear Solid 3"
    )
    assert reviewed_title_key("Game 1") != reviewed_title_key("Game 2")
    assert reviewed_title_key("Game 1-2") != reviewed_title_key("Game 12")
    assert reviewed_title_key("Game 1 2") != reviewed_title_key("Game 12")
    assert reviewed_title_key("Game+") != reviewed_title_key("Game")
    assert reviewed_title_key("刺客信条：幻景") != reviewed_title_key("刺客教條：幻象")
