"""Unified search uses source aliases without AI translation or identity guesses."""

from __future__ import annotations

import asyncio
import json
import time
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, cast

import pytest

from game_market_intel.api.bff_research_observation import BffResearchObservation
from game_market_intel.api.bff_trial_runtime import BffTrialResearch
from game_market_intel.identity.game_match_models import GameIdentityMatchResolveRequest
from game_market_intel.identity.game_matches import GameIdentityMatchService
from game_market_intel.identity.models import NameIdentityRequest
from game_market_intel.identity.service import (
    IdentityResolverService,
    IdentityServiceError,
    IdentityServiceResult,
)
from game_market_intel.identity.wikidata import (
    WikidataIdentityService,
    WikidataIdentityServiceError,
    WikidataIdentityServiceResult,
    WikidataMatchEnrichment,
)
from game_market_intel.identity.wikidata_transport import (
    HttpxWikidataIdentityClient,
    WikidataHttpResponse,
)
from game_market_intel.research_reports.trial_policy import TrialSelection, trial_scope
from game_market_intel.services.source_acquisition import SourceAcquisitionGate

if TYPE_CHECKING:
    import test_game_identity as igdb
    import test_game_identity_matches as matches
    import test_research_trial_policy as trial
    from test_research_trial_transport import Admission
else:
    from tests.unit import test_game_identity as igdb
    from tests.unit import test_game_identity_matches as matches
    from tests.unit import test_research_trial_policy as trial
    from tests.unit.test_research_trial_transport import Admission


class RecordingIgdb:
    def __init__(self, result: IdentityServiceResult) -> None:
        self.requests: list[NameIdentityRequest] = []
        self.result = result

    async def resolve(self, request: object) -> IdentityServiceResult:
        assert isinstance(request, NameIdentityRequest)
        self.requests.append(request)
        return self.result


@pytest.mark.parametrize("language", ["en", "zh-Hans", "zh-Hant"])
@pytest.mark.parametrize("query", ["合成灯笼", "合成燈籠"])
def test_source_name_bridges_han_query_but_preserves_original_and_novel(
    language: str, query: str
) -> None:
    english = "Synthetic Lantern"
    wiki = matches._FakeWikidataService(
        result=matches._wikidata_result(
            matches._wikidata_candidate("Q101", english, "2023 video game"),
            matches._wikidata_candidate("Q102", english, "2014 novel"),
            requested_language=language,
            match_enrichments=(
                matches._wikidata_enrichment("Q101", titles=(query, english)),
            ),
        )
    )
    source = RecordingIgdb(
        matches._igdb_result(matches._igdb_candidate(101, english, qid="Q101"))
    )
    service = GameIdentityMatchService(
        cast(IdentityResolverService, source), cast(WikidataIdentityService, wiki)
    )
    result = asyncio.run(
        service.resolve(
            GameIdentityMatchResolveRequest(
                game_name=query, language=language, platform="PC", region="US"
            )
        )
    ).data
    assert len(source.requests) == wiki.calls == 1
    assert source.requests[0].game_name == english
    assert source.requests[0].language == language
    assert source.requests[0].platform == "PC" and source.requests[0].region == "US"
    assert result.requested_name == query and result.requested_language == language
    assert len(result.provider_records) == 3
    game = next(item for item in result.matches if item.game_likeness == "likely_game")
    novel = next(
        item for item in result.matches if item.game_likeness == "likely_non_game"
    )
    assert game.match_classification == "strong_match"
    assert novel.capabilities.identity_selectable is False


@pytest.mark.parametrize(
    "case", ["multiple", "unenriched", "missing", "no_latin", "long", "english"]
)
def test_ambiguous_or_unusable_alias_keeps_original_query(case: str) -> None:
    query = "Synthetic Lantern" if case == "english" else "合成燈籠"
    titles = (
        ("合成燈籠",)
        if case == "no_latin"
        else ("A" * 121 if case == "long" else "Source Name",)
    )
    enrichments: tuple[WikidataMatchEnrichment, ...] = (
        ()
        if case == "missing"
        else (matches._wikidata_enrichment("Q101", titles=titles),)
    )
    if case == "multiple":
        enrichments += (matches._wikidata_enrichment("Q102", titles=("Other Game",)),)
    wiki = matches._FakeWikidataService(
        result=matches._wikidata_result(
            matches._wikidata_candidate("Q101", "Source Name", "video game"),
            matches._wikidata_candidate(
                "Q102",
                "Other Game",
                "video game" if case in {"multiple", "unenriched"} else "novel",
            ),
            match_enrichments=enrichments,
        )
    )
    source = RecordingIgdb(matches._igdb_result())
    service = GameIdentityMatchService(
        cast(IdentityResolverService, source), cast(WikidataIdentityService, wiki)
    )
    asyncio.run(service.resolve(GameIdentityMatchResolveRequest(game_name=query)))
    assert [item.game_name for item in source.requests] == [query]
    assert wiki.calls == 1


def test_slow_source_name_does_not_cancel_wikidata_or_repeat_igdb(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "game_market_intel.identity.game_matches.SOURCE_NAME_WAIT_SECONDS", 0.01
    )

    async def run() -> None:
        igdb_started = asyncio.Event()

        class SlowWiki:
            async def resolve_for_matching(
                self, _request: object
            ) -> WikidataIdentityServiceResult:
                await igdb_started.wait()
                return matches._wikidata_result(
                    matches._wikidata_candidate(
                        "Q101", "Synthetic Lantern", "video game"
                    )
                )

        class StartIgdb(RecordingIgdb):
            async def resolve(self, request: object) -> IdentityServiceResult:
                igdb_started.set()
                return await super().resolve(request)

        source = StartIgdb(matches._igdb_result())
        result = await GameIdentityMatchService(
            cast(IdentityResolverService, source),
            cast(WikidataIdentityService, SlowWiki()),
        ).resolve(GameIdentityMatchResolveRequest(game_name="合成燈籠"))
        assert [item.game_name for item in source.requests] == ["合成燈籠"]
        assert result.data.provider_statuses[0].status == "completed"
        assert result.data.provider_statuses[1].status == "empty"

    asyncio.run(run())


def test_canceling_han_name_wait_cleans_tasks_and_releases_service() -> None:
    async def run() -> None:
        started = asyncio.Event()
        stopped = asyncio.Event()

        class WaitingWiki:
            calls = 0

            async def resolve_for_matching(
                self, _request: object
            ) -> WikidataIdentityServiceResult:
                self.calls += 1
                if self.calls == 1:
                    started.set()
                    try:
                        await asyncio.Event().wait()
                    finally:
                        stopped.set()
                return matches._wikidata_result()

        wiki = WaitingWiki()
        source = RecordingIgdb(matches._igdb_result())
        service = GameIdentityMatchService(
            cast(IdentityResolverService, source), cast(WikidataIdentityService, wiki)
        )
        request = GameIdentityMatchResolveRequest(game_name="合成燈籠")
        pending = asyncio.create_task(service.resolve(request))
        await started.wait()
        pending.cancel()
        with pytest.raises(asyncio.CancelledError):
            await pending
        assert stopped.is_set() and source.requests == []
        await service.resolve(request)
        assert len(source.requests) == 1 and wiki.calls == 2

    asyncio.run(run())


def test_wikidata_failure_does_not_prevent_han_igdb_search() -> None:
    wiki = matches._FakeWikidataService(
        error=WikidataIdentityServiceError(
            "identity_upstream", "Synthetic source unavailable", 503
        )
    )
    source = RecordingIgdb(
        matches._igdb_result(matches._igdb_candidate(101, "合成燈籠"))
    )
    result = asyncio.run(
        GameIdentityMatchService(
            cast(IdentityResolverService, source), cast(WikidataIdentityService, wiki)
        ).resolve(GameIdentityMatchResolveRequest(game_name="合成燈籠"))
    ).data
    assert [item.game_name for item in source.requests] == ["合成燈籠"]
    assert result.provider_statuses[1].status == "completed"
    assert result.provider_statuses[0].status == "failed"


def test_language_code_substring_never_ranks_localized_title() -> None:
    lower, higher = igdb._game(100), igdb._game(200)
    higher["game_localizations"] = [{"name": "Garden"}]
    values = igdb.project_igdb_candidates(
        [higher, lower],
        NameIdentityRequest(mode="name", game_name="Synthetic Quest", language="en"),
    )
    assert [item.source_game_id for item in values] == [100, 200]
    assert all(
        "Language hint" not in reason
        for item in values
        for reason in item.match_reasons
    )


@pytest.mark.parametrize("language", ["en", "zh-CN", "zh-TW"])
def test_search_presentation_locale_keeps_scope_and_evidence_boundaries(
    language: str,
) -> None:
    scope = trial_scope(
        TrialSelection.model_validate(
            {
                "igdb_id": 1950,
                "selected_title": "Clockwork Orchard",
                "language": language,
            }
        ),
        trial.candidate(),
        revision=1,
        window=trial.window(),
        now=trial.NOW,
        use_versions=(),
    )
    assert scope.locale == language
    assert scope.country == "US" and scope.currency == "USD"
    assert type(scope).model_validate_json(scope.model_dump_json()) == scope


@pytest.mark.parametrize("language", ["en", "zh-Hans", "zh-Hant"])
@pytest.mark.parametrize("query", ["Synthetic Lantern", "合成灯笼", "合成燈籠"])
def test_wikidata_search_never_filters_out_other_name_languages(
    language: str, query: str
) -> None:
    class Capture(HttpxWikidataIdentityClient):
        async def _request(
            self,
            stage: Any,
            params: tuple[tuple[str, str], ...],
            *,
            timeout_seconds: float,
        ) -> WikidataHttpResponse:
            values = dict(params)
            assert stage == "search" and values["search"] == query
            assert values["language"] == values["uselang"] == language
            assert "strictlanguage" not in values
            assert values["limit"] == "5"
            return WikidataHttpResponse(200, "application/json", None, False, b"{}")

    asyncio.run(Capture().search_entities(query, language, timeout_seconds=5.0))


def test_private_identity_emits_only_projection_stage_and_still_revokes() -> None:
    receipts: list[str] = []
    transport = igdb.FakeIdentityTransport()
    game = igdb._game(name="PRIVATE_CANARY")
    game["release_dates"] = igdb._release_dates(33)
    transport.games_response = igdb._json_response([game])
    admission = Admission()
    runtime = cast(
        BffTrialResearch,
        SimpleNamespace(
            require_owner=lambda owner: None,
            configuration=SimpleNamespace(version="private-research-v2"),
            admission=admission,
            identity_transport=transport,
            keys=SimpleNamespace(
                configured=lambda source: True, igdb=lambda: igdb._CREDENTIALS
            ),
            monotonic=time.monotonic,
            clock=lambda: trial.NOW,
            observation=BffResearchObservation(receipts.append),
            source_gate=SourceAcquisitionGate(),
        ),
    )

    async def run() -> None:
        async with BffTrialResearch.identity(runtime, trial.OWNER) as (service, _):
            with pytest.raises(IdentityServiceError, match="invalid identity response"):
                await service.resolve(
                    NameIdentityRequest(mode="name", game_name="合成燈籠")
                )

    asyncio.run(run())
    assert transport.calls == ["token", "validate", "query", "revoke"]
    assert admission.calls[-1][0] == "close"
    assert len(receipts) == 1
    row = json.loads(receipts[0])
    assert row["event"] == "identity_rejected"
    assert row["category"] == "igdb.projection" and row["code"] == "release_dates"
    assert "PRIVATE_CANARY" not in receipts[0] and "合成燈籠" not in receipts[0]
