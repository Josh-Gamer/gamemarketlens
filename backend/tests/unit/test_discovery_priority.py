"""Main-game discovery and relevance regression tests, with no live collection."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from typing import TYPE_CHECKING, cast

import pytest

from game_market_intel.identity.discovery_priority import source_identity_request
from game_market_intel.identity.game_match_models import GameIdentityMatchResolveRequest
from game_market_intel.identity.game_matches import GameIdentityMatchService
from game_market_intel.identity.models import NameIdentityRequest
from game_market_intel.identity.service import (
    IdentityResolverService,
    IdentityServiceResult,
)
from game_market_intel.identity.transport import IdentityHttpResponse
from game_market_intel.identity.wikidata import (
    WikidataIdentityService,
    WikidataIdentityServiceError,
    WikidataMatchEnrichment,
)

if TYPE_CHECKING:
    import test_game_identity as igdb
    import test_game_identity_matches as matches
else:
    from tests.unit import test_game_identity as igdb
    from tests.unit import test_game_identity_matches as matches


@pytest.mark.parametrize(
    "scenario", ["quick", "slow", "conflict", "error", "alias", "hints"]
)
def test_bound_name_does_not_turn_into_an_id(scenario: str) -> None:
    title = "Assassin's Creed Mirage" if scenario == "alias" else "Synthetic Orbit"
    request = GameIdentityMatchResolveRequest(
        game_name=title,
        language="zh-CN" if scenario == "hints" else "en",
        platform="Windows" if scenario == "hints" else None,
        region="US" if scenario == "hints" else None,
        release_or_edition="Base" if scenario == "hints" else None,
    )
    ids = ("501", "502") if scenario == "conflict" else ("501",)
    wiki = matches._FakeWikidataService(
        matches._wikidata_result(
            matches._wikidata_candidate("Q501", title, "video game"),
            requested_language=request.language,
            match_enrichments=(
                matches._wikidata_enrichment(
                    "Q501", titles=(title,), igdb_game_ids=ids
                ),
            ),
        ),
        delay=0.25 if scenario == "slow" else 0.0,
    )
    if scenario == "error":
        wiki.error = WikidataIdentityServiceError("identity_timeout", "private", 503)
    seen: list[object] = []

    class Names:
        async def resolve(self, request: object) -> IdentityServiceResult:
            seen.append(request)
            return matches._igdb_result(matches._igdb_candidate(501, title))

    service = GameIdentityMatchService(
        Names(),
        cast(WikidataIdentityService, wiki),
        name_only=True,
    )
    found = asyncio.run(service.resolve(request)).data
    assert seen == [NameIdentityRequest(mode="name", **request.model_dump())]
    assert wiki.calls == 1 and any(r.provider == "igdb" for r in found.provider_records)
    assert found.metadata.agent_call_count == found.metadata.report_request_count == 0


class QueryTransport(igdb.FakeIdentityTransport):
    def __init__(self) -> None:
        super().__init__()
        self.queries: list[str] = []

    async def query_games(
        self, client_id: str, token: str, query: str, *, timeout_seconds: float
    ) -> IdentityHttpResponse:
        self.queries.append(query)
        return await super().query_games(
            client_id, token, query, timeout_seconds=timeout_seconds
        )


@pytest.mark.parametrize("language", ["en", "zh-Hans", "zh-Hant"])
@pytest.mark.parametrize("query", ["Synthetic Orbit", "orbit", "合成轨道", "合成軌道"])
def test_source_link_finds_base_without_fuzzy_update_window(
    language: str, query: str
) -> None:
    transport = QueryTransport()
    transport.games_response = igdb._json_response([igdb._game(501, "Synthetic Orbit")])
    wiki = matches._FakeWikidataService(
        matches._wikidata_result(
            matches._wikidata_candidate("Q501", "合成轨道", "2023 video game"),
            matches._wikidata_candidate("Q502", "Synthetic Orbit: Music", "album"),
            requested_language=language,
            match_enrichments=(
                matches._wikidata_enrichment(
                    "Q501",
                    titles=("Synthetic Orbit", "Orbit", "合成轨道", "合成軌道"),
                    igdb_game_ids=("501",),
                ),
            ),
        )
    )
    service = GameIdentityMatchService(
        IdentityResolverService(transport, igdb._CREDENTIALS),
        cast(WikidataIdentityService, wiki),
    )
    found = asyncio.run(
        service.resolve(
            GameIdentityMatchResolveRequest(game_name=query, language=language)
        )
    ).data
    assert len(transport.queries) == wiki.calls == 1
    assert transport.queries[0].startswith("where id = 501;")
    assert transport.queries[0].endswith("limit 1;")
    assert transport.calls == ["token", "validate", "query", "revoke"]
    assert found.requested_name == query and found.requested_language == language
    assert found.matches[0].display_title == "Synthetic Orbit"
    assert found.matches[0].match_classification == "strong_match"
    assert found.metadata.agent_call_count == found.metadata.report_request_count == 0
    assert found.matches[0].capabilities.report_generation_ready is False


@pytest.mark.parametrize(
    "case",
    [
        "no_id",
        "multiple_ids",
        "malformed_id",
        "non_game",
        "unverified",
        "homonym",
        "similar",
    ],
)
def test_source_identifier_narrowing_requires_unique_exact_verified_game(
    case: str,
) -> None:
    item = matches._wikidata_enrichment(
        "Q501", titles=("Synthetic Orbit",), igdb_game_ids=("501",)
    )
    if case == "no_id":
        item = replace(item, igdb_game_ids=())
    elif case == "multiple_ids":
        item = replace(item, igdb_game_ids=("501", "502"))
    elif case == "malformed_id":
        item = replace(item, igdb_game_ids=("501; where id = 1",))
    elif case == "non_game":
        item = replace(item, is_video_game=False, entity_class=None)
    candidates = [matches._wikidata_candidate("Q501", "Synthetic Orbit", "video game")]
    enrichments: tuple[WikidataMatchEnrichment, ...] = (
        () if case == "unverified" else (item,)
    )
    if case == "homonym":
        candidates.append(matches._wikidata_candidate("Q502", "Synthetic Orbit", None))
        enrichments += (
            matches._wikidata_enrichment(
                "Q502", titles=("Synthetic Orbit",), igdb_game_ids=("502",)
            ),
        )
    data = matches._wikidata_result(*candidates).data
    query = "Synthetic" if case == "similar" else "Synthetic Orbit"
    assert (
        source_identity_request(
            NameIdentityRequest(mode="name", game_name=query),
            data,
            enrichments,
        )
        is None
    )


@pytest.mark.parametrize("enriched_homonym", [False, True])
def test_non_game_homonym_does_not_hide_verified_game(enriched_homonym: bool) -> None:
    transport = QueryTransport()
    transport.games_response = igdb._json_response([igdb._game(501, "Synthetic Orbit")])
    game = matches._wikidata_enrichment(
        "Q501", titles=("Synthetic Orbit", "Orbit"), igdb_game_ids=("501",)
    )
    person = replace(
        matches._wikidata_enrichment("Q502", titles=("Orbit",)),
        is_video_game=False,
        entity_class=None,
        instance_of_ids=("Q5",),
    )
    wiki = matches._FakeWikidataService(
        matches._wikidata_result(
            matches._wikidata_candidate("Q501", "Synthetic Orbit", "video game"),
            matches._wikidata_candidate("Q502", "Orbit", "monk"),
            match_enrichments=(game, person) if enriched_homonym else (game,),
        )
    )
    found = asyncio.run(
        GameIdentityMatchService(
            IdentityResolverService(transport, igdb._CREDENTIALS),
            cast(WikidataIdentityService, wiki),
        ).resolve(GameIdentityMatchResolveRequest(game_name="orbit"))
    ).data
    assert len(transport.queries) == 1
    assert transport.queries[0].startswith("where id = 501;")
    assert found.matches[0].match_classification == "strong_match"
    assert len(found.provider_records) == 3  # the other homonym remains separate
    assert len(found.matches) == 2
    assert found.metadata.agent_call_count == found.metadata.report_request_count == 0


@pytest.mark.parametrize("case", ["wrong_id", "multiple_rows", "invalid_core", "empty"])
def test_exact_lookup_never_publishes_an_unverified_replacement(case: str) -> None:
    transport = QueryTransport()
    row = igdb._game(502 if case == "wrong_id" else 501, "Synthetic Orbit")
    if case == "invalid_core":
        row["name"] = ""
    rows = [] if case == "empty" else [row]
    if case == "multiple_rows":
        rows.append(igdb._game(502, "Other"))
    transport.games_response = igdb._json_response(rows)
    wiki = matches._FakeWikidataService(
        matches._wikidata_result(
            matches._wikidata_candidate("Q501", "Synthetic Orbit", "video game"),
            match_enrichments=(
                matches._wikidata_enrichment(
                    "Q501", titles=("Synthetic Orbit",), igdb_game_ids=("501",)
                ),
            ),
        )
    )
    found = asyncio.run(
        GameIdentityMatchService(
            IdentityResolverService(transport, igdb._CREDENTIALS),
            cast(WikidataIdentityService, wiki),
        ).resolve(GameIdentityMatchResolveRequest(game_name="Synthetic Orbit"))
    ).data
    assert transport.calls == ["token", "validate", "query", "revoke"]
    assert len(transport.queries) == 1  # no fallback fan-out or hidden retry
    assert all(record.provider == "wikidata" for record in found.provider_records)
    assert found.provider_statuses[1].status == (
        "empty" if case == "empty" else "failed"
    )


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("Orbit", "Zeta"),
        ("Orbit Deluxe", "Orbit Deluxe"),
        ("Orbit Update", "Orbit Update"),
        ("Synthetic", "Synthetic Base"),
    ],
)
def test_relevance_and_base_game_priority_precede_alphabetical_title(
    query: str, expected: str
) -> None:
    records = [
        matches._igdb_candidate(501, "Zeta", aliases=("Orbit",)),
        matches._igdb_candidate(
            502, "Orbit Deluxe", entity_class="bundle", version_parent=501
        ),
        matches._igdb_candidate(
            503, "Orbit Update", entity_class="update", parent_game=501
        ),
        matches._igdb_candidate(
            504, "Synthetic AAA Update", entity_class="update", parent_game=505
        ),
        matches._igdb_candidate(505, "Synthetic Base"),
    ]
    service = matches._service(
        matches._FakeIgdbService(matches._igdb_result(*records)),
        matches._FakeWikidataService(matches._wikidata_result()),
    )
    found = asyncio.run(
        service.resolve(GameIdentityMatchResolveRequest(game_name=query))
    ).data
    assert found.matches[0].display_title == expected
    assert len(found.provider_records) == len(records)
    assert len(found.matches) == len(records)
