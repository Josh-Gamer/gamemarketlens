"""Publisher query aliases recover names without manufacturing provider identities."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, cast

import pytest

from game_market_intel.identity.game_match_models import GameIdentityMatchResolveRequest
from game_market_intel.identity.game_matches import GameIdentityMatchService
from game_market_intel.identity.models import NameIdentityRequest
from game_market_intel.identity.service import IdentityResolverService
from game_market_intel.identity.wikidata import WikidataIdentityService
from game_market_intel.identity.wikidata_models import WikidataIdentityResolveRequest

if TYPE_CHECKING:
    import test_game_identity_matches as fixtures
    from test_discovery_alias import AliasService
    from test_unified_game_search import RecordingIgdb
else:
    from tests.unit import test_game_identity_matches as fixtures
    from tests.unit.test_discovery_alias import AliasService
    from tests.unit.test_unified_game_search import RecordingIgdb

ENGLISH = "Assassin's Creed Mirage"


@pytest.mark.parametrize("language", ["en", "zh-Hans", "zh-Hant"])
@pytest.mark.parametrize(
    "query",
    [
        "刺客信条：幻景",
        "刺客信条幻景",
        "刺客信条 幻景",
        "刺客信条 : 幻景",
        "刺客教條：幻象",
        "刺客教條幻象",
        "刺客教條 幻象",
    ],
)
def test_official_regional_names_share_bounded_provider_query(
    language: str, query: str
) -> None:
    request = GameIdentityMatchResolveRequest(
        game_name=query,
        language=language,
        platform="PC",
        region="US",
        release_or_edition="Deluxe Edition",
    )
    igdb, wiki = request.provider_requests()
    assert igdb.game_name == wiki.game_name == ENGLISH
    assert igdb.language == wiki.language == language
    assert (igdb.platform, igdb.region, igdb.release_or_edition) == (
        "PC",
        "US",
        "Deluxe Edition",
    )
    assert request.game_name == query
    assert request.language == language


@pytest.mark.parametrize(
    "query",
    [
        "幻景",
        "幻象",
        "刺客信条",
        "刺客信条：幻景 豪华版",
        "刺客信条：幻景 2",
        "刺客信条：幻景 DLC",
        "刺客信条-幻景",
        "Synthetic Mirage",
        "Assassin's Creed: Mirage",
        "Metal Gear Solid Δ: Snake Eater",
        "Metal Gear Solid Delta: Snake Eater",
    ],
)
def test_unlisted_or_version_specific_names_are_not_rewritten(query: str) -> None:
    request = GameIdentityMatchResolveRequest(game_name=query)
    igdb, wiki = request.provider_requests()
    assert igdb.game_name == wiki.game_name
    assert igdb.game_name != ENGLISH
    assert request.game_name == query


@pytest.mark.parametrize("igdb_only", [False, True])
@pytest.mark.parametrize("case", ["empty", "linked", "unlinked"])
def test_edition_hint_search_keeps_provider_truth_and_permission_boundaries(
    igdb_only: bool, case: str
) -> None:
    # A separate edition hint retains name discovery rather than a base-ID lookup.
    # Deliberately synthetic returned IDs must still come from the provider.
    source = RecordingIgdb(
        fixtures._igdb_result(
            *(
                ()
                if case == "empty"
                else (
                    fixtures._igdb_candidate(
                        101, ENGLISH, qid="Q101" if case == "linked" else None
                    ),
                )
            )
        )
    )
    wiki = AliasService(
        fixtures._wikidata_result(
            *(
                ()
                if case == "empty"
                else (fixtures._wikidata_candidate("Q101", ENGLISH, "video game"),)
            )
        )
    )
    result = asyncio.run(
        GameIdentityMatchService(
            cast(IdentityResolverService, source),
            cast(WikidataIdentityService, wiki),
            igdb_only=igdb_only,
        ).resolve(
            GameIdentityMatchResolveRequest(
                game_name="刺客信条：幻景", language="en", release_or_edition="Deluxe"
            )
        )
    ).data
    assert len(source.requests) == 1
    assert source.requests[0].game_name == ENGLISH
    assert len(wiki.requests) == (0 if igdb_only else 1)
    assert all(request.game_name == ENGLISH for request in wiki.requests)
    assert result.requested_name == "刺客信条：幻景"
    assert result.requested_language == "en"
    if case == "empty":
        assert result.matches == ()
        assert result.provider_records == ()
    elif igdb_only:
        assert len(result.provider_records) == len(result.matches) == 1
    else:
        assert len(result.provider_records) == 2
        assert len(result.matches) == 1
        assert result.matches[0].match_classification == (
            "strong_match" if case == "linked" else "possible_match"
        )
        assert result.matches[0].capabilities.report_generation_ready is False


def test_standalone_provider_contracts_do_not_change_the_input() -> None:
    assert (
        NameIdentityRequest(mode="name", game_name="刺客信条：幻景").game_name
        == "刺客信条：幻景"
    )
    assert (
        WikidataIdentityResolveRequest(game_name="刺客信条：幻景").game_name
        == "刺客信条：幻景"
    )
