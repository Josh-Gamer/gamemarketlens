"""Bounded source-derived alias search; names never substitute for cross-IDs."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from typing import TYPE_CHECKING, Literal, cast

import pytest

from game_market_intel.identity import game_matches
from game_market_intel.identity.game_match_models import GameIdentityMatchResolveRequest
from game_market_intel.identity.game_matches import GameIdentityMatchService
from game_market_intel.identity.service import IdentityResolverService
from game_market_intel.identity.wikidata import (
    WikidataIdentityService,
    WikidataIdentityServiceError,
    WikidataIdentityServiceResult,
    WikidataIdentityServiceWarning,
)
from game_market_intel.identity.wikidata_models import WikidataIdentityResolveRequest

if TYPE_CHECKING:
    import test_game_identity_matches as fixtures
else:
    from tests.unit import test_game_identity_matches as fixtures


class AliasService(fixtures._FakeWikidataService):
    def __init__(self, result: WikidataIdentityServiceResult) -> None:
        super().__init__(result=result)
        self.requests: list[WikidataIdentityResolveRequest] = []
        self.started = asyncio.Event()
        self.finished = False

    async def resolve_for_matching(
        self, _request: object
    ) -> WikidataIdentityServiceResult:
        assert isinstance(_request, WikidataIdentityResolveRequest)
        self.requests.append(_request)
        self.started.set()
        try:
            return await super().resolve_for_matching(_request)
        finally:
            self.finished = True


def setup(
    *, linked: bool = True, language: str = "en"
) -> tuple[
    GameIdentityMatchService,
    fixtures._FakeIgdbService,
    fixtures._FakeWikidataService,
    AliasService,
]:
    igdb = fixtures._FakeIgdbService(
        fixtures._igdb_result(fixtures._igdb_candidate(501, "Synthetic Orbit"))
    )
    wiki = fixtures._FakeWikidataService(
        fixtures._wikidata_result(requested_language=language)
    )
    alias = AliasService(
        fixtures._wikidata_result(
            fixtures._wikidata_candidate("Q501", "合成轨道", "video game"),
            requested_language=language,
            match_enrichments=(
                fixtures._wikidata_enrichment(
                    "Q501",
                    titles=("Synthetic Orbit", "合成轨道"),
                    igdb_game_ids=("501",) if linked else (),
                ),
            ),
        )
    )
    service = GameIdentityMatchService(
        cast(IdentityResolverService, igdb),
        cast(WikidataIdentityService, wiki),
        wikidata_alias_service=cast(WikidataIdentityService, alias),
    )
    return service, igdb, wiki, alias


@pytest.mark.parametrize("language", ["en", "zh-Hans", "zh-Hant"])
@pytest.mark.parametrize("query", ["合成轨道", "合成軌道", "Orbit"])
def test_one_source_name_preserves_original_request_and_exact_link(
    language: str, query: str
) -> None:
    service, igdb, wiki, alias = setup(language=language)
    found = asyncio.run(
        service.resolve(
            GameIdentityMatchResolveRequest(game_name=query, language=language)
        )
    ).data
    assert igdb.calls == wiki.calls == alias.calls == 1
    assert alias.requests == [
        WikidataIdentityResolveRequest(game_name="Synthetic Orbit", language=language)
    ]
    assert found.requested_name == query and found.requested_language == language
    assert found.matches[0].match_classification == "strong_match"
    assert len(found.matches) == 1 and len(found.provider_records) == 2
    assert found.metadata.agent_call_count == found.metadata.report_request_count == 0


def test_unlinked_similar_title_remains_separate() -> None:
    service, _, _, alias = setup(linked=False)
    found = asyncio.run(
        service.resolve(GameIdentityMatchResolveRequest(game_name="合成轨道"))
    ).data
    assert alias.calls == 1
    assert len(found.provider_records) == 2
    assert all(len(match.member_record_ids) == 1 for match in found.matches)


@pytest.mark.parametrize(
    "case",
    [
        "existing_wiki",
        "failed_wiki",
        "partial_empty",
        "ambiguous_igdb",
        "dlc",
        "parent",
        "version",
        "non_latin",
        "same_name",
        "disabled",
        "igdb_only",
        "oversized",
    ],
)
def test_fallback_is_not_a_retry_or_ambiguity_override(case: str) -> None:
    service, igdb, wiki, alias = setup()
    query = "合成轨道"
    if case == "existing_wiki":
        wiki.result = fixtures._wikidata_result(
            fixtures._wikidata_candidate("Q502", "Uncertain", None)
        )
    elif case == "failed_wiki":
        wiki.error = WikidataIdentityServiceError("identity_timeout", "Timeout", 504)
    elif case == "partial_empty":
        assert wiki.result is not None
        wiki.result = replace(
            wiki.result,
            warnings=(WikidataIdentityServiceWarning("identity_partial", "Omitted"),),
        )
    elif case == "ambiguous_igdb":
        igdb.result = fixtures._igdb_result(
            fixtures._igdb_candidate(501, "Synthetic Orbit"),
            fixtures._igdb_candidate(502, "Synthetic Orbit Two"),
        )
    elif case in {"dlc", "parent", "version", "non_latin", "oversized"}:
        igdb.result = fixtures._igdb_result(
            fixtures._igdb_candidate(
                501,
                "合成轨道"
                if case == "non_latin"
                else ("X" * 121 if case == "oversized" else "Synthetic Orbit"),
                entity_class="DLC" if case == "dlc" else "main/base game",
                parent_game=500 if case == "parent" else None,
                version_title="Deluxe" if case == "version" else None,
            )
        )
    elif case == "same_name":
        query = "Synthetic Orbit"
    elif case in {"disabled", "igdb_only"}:
        service = GameIdentityMatchService(
            cast(IdentityResolverService, igdb),
            cast(WikidataIdentityService, wiki),
            igdb_only=case == "igdb_only",
        )
    asyncio.run(service.resolve(GameIdentityMatchResolveRequest(game_name=query)))
    assert alias.calls == 0


@pytest.mark.parametrize("failure", ["timeout", "upstream"])
def test_secondary_failure_keeps_original_igdb_record(failure: str) -> None:
    service, _, _, alias = setup()
    category: Literal["identity_timeout", "identity_upstream"] = (
        "identity_timeout" if failure == "timeout" else "identity_upstream"
    )
    alias.error = WikidataIdentityServiceError(category, "Synthetic failure", 502)
    found = asyncio.run(
        service.resolve(GameIdentityMatchResolveRequest(game_name="合成轨道"))
    ).data
    assert alias.calls == 1
    assert len(found.provider_records) == 1
    assert found.provider_records[0].provider == "igdb"
    assert found.provider_statuses[0].status == "failed"


def test_alias_uses_remaining_original_deadline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service, igdb, _, alias = setup()
    monkeypatch.setattr(game_matches, "AGGREGATE_OVERALL_TIMEOUT_SECONDS", 0.10)
    igdb.delay = 0.04
    alias.delay = 1
    found = asyncio.run(
        service.resolve(GameIdentityMatchResolveRequest(game_name="合成轨道"))
    ).data
    assert alias.calls == 1 and alias.finished
    assert len(found.provider_records) == 1
    assert found.provider_statuses[0].error_category == "identity_timeout"


def test_cancellation_drains_alias_and_releases_guard() -> None:
    async def run() -> None:
        service, _, _, alias = setup()
        alias.delay = 60
        task = asyncio.create_task(
            service.resolve(GameIdentityMatchResolveRequest(game_name="合成轨道"))
        )
        await alias.started.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert alias.finished
        alias.delay = 0
        found = await service.resolve(
            GameIdentityMatchResolveRequest(game_name="合成轨道")
        )
        assert found.data.matches[0].match_classification == "strong_match"
        assert alias.calls == 2

    asyncio.run(run())
