"""Search whitespace equivalence without title-only source association."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import pytest
from pydantic import ValidationError

from game_market_intel.identity.discovery_priority import source_identity_request
from game_market_intel.identity.game_match_models import GameIdentityMatchResolveRequest
from game_market_intel.identity.game_matches import GameIdentityMatchService
from game_market_intel.identity.models import NameIdentityRequest

if TYPE_CHECKING:
    import test_game_identity_matches as matches
else:
    from tests.unit import test_game_identity_matches as matches


@pytest.mark.parametrize("language", ["en", "zh-Hans", "zh-Hant"])
@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("33号远征队", "33号远征队"),
        ("33 号远征队", "33号远征队"),
        ("33　号远征队", "33号远征队"),
        ("３３ 号 远征队", "33号远征队"),
        ("33 號遠征隊", "33號遠征隊"),
        ("光與影： 33 號遠征隊", "光與影: 33號遠征隊"),
        ("远征队 33", "远征队33"),
        ("God of War", "God of War"),
        ("  Clair Obscur: Expedition 33  ", "Clair Obscur: Expedition 33"),
        ("Final  Fantasy  1 2", "Final Fantasy 1 2"),
        ("游戏 X 33", "游戏 X 33"),
    ],
)
def test_provider_queries_normalize_spacing_without_changing_user_request(
    language: str, query: str, expected: str
) -> None:
    request = GameIdentityMatchResolveRequest(game_name=query, language=language)
    original = request.model_dump_json()
    igdb, wiki = request.provider_requests()
    assert igdb.game_name == wiki.game_name == expected
    assert igdb.language == wiki.language == language
    assert request.model_dump_json() == original


@pytest.mark.parametrize("query", ["ﬃ" * 120, "ﬄ" * 120])
def test_compatibility_expansion_keeps_valid_query_within_existing_bounds(
    query: str,
) -> None:
    request = GameIdentityMatchResolveRequest(game_name=query)
    igdb, wiki = request.provider_requests()
    assert igdb.game_name == wiki.game_name == query


@pytest.mark.parametrize("query", ["33\n号远征队", "33\t号远征队", "33\x00号远征队"])
def test_unsafe_input_is_rejected_before_search_normalization(query: str) -> None:
    with pytest.raises(ValidationError):
        GameIdentityMatchResolveRequest(game_name=query)


@pytest.mark.parametrize("language", ["en", "zh-Hans", "zh-Hant"])
@pytest.mark.parametrize("query", ["33号远征队", "33 号远征队", "３３　号远征队"])
def test_aggregate_retains_original_query_and_source_fields(
    language: str, query: str
) -> None:
    igdb = matches._FakeIgdbService(
        matches._igdb_result(
            matches._igdb_candidate(
                501, "Synthetic Expedition 33", aliases=("合成远征队33",)
            )
        )
    )
    wiki = matches._FakeWikidataService(
        matches._wikidata_result(requested_language=language)
    )
    result = asyncio.run(
        matches._service(igdb, wiki).resolve(
            GameIdentityMatchResolveRequest(game_name=query, language=language)
        )
    ).data
    assert igdb.calls == wiki.calls == 1
    assert result.requested_name == query
    assert result.requested_language == language
    assert result.provider_records[0].display_title == "Synthetic Expedition 33"
    assert result.provider_records[0].aliases == ("合成远征队33",)
    assert result.matches[0].match_classification == "single_source"
    assert result.metadata.agent_call_count == result.metadata.report_request_count == 0


def test_spaced_alias_can_narrow_only_through_verified_cross_id() -> None:
    candidate = matches._wikidata_candidate("Q501", "合成远征队33", "video game")
    game = matches._wikidata_enrichment(
        "Q501", titles=("合成远征队33",), igdb_game_ids=("501",)
    )
    data = matches._wikidata_result(candidate).data
    request = NameIdentityRequest(mode="name", game_name="合成 远征队 33")
    exact = source_identity_request(request, data, (game,))
    assert exact is not None and exact.igdb_id == 501
    assert source_identity_request(request, data, ()) is None


def test_spacing_never_merges_independent_similar_titles() -> None:
    igdb = matches._FakeIgdbService(
        matches._igdb_result(matches._igdb_candidate(501, "合成远征队33"))
    )
    wiki = matches._FakeWikidataService(
        matches._wikidata_result(
            matches._wikidata_candidate("Q502", "合成 远征队 33", None)
        )
    )
    service: GameIdentityMatchService = matches._service(igdb, wiki)
    result = asyncio.run(
        service.resolve(GameIdentityMatchResolveRequest(game_name="合成 远征队 33"))
    ).data
    assert len(result.provider_records) == 2
    assert all(len(item.member_record_ids) == 1 for item in result.matches)
