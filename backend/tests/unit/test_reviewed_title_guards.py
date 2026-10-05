"""Local title hints retain durable admission, failure and HTTP observation guards."""

from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING, cast
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from game_market_intel.api.bff_trial_identity import TrialIdentityTransport
from game_market_intel.api.request_diagnostics import RequestDiagnostics
from game_market_intel.identity.discovery_observation import emit_discovery
from game_market_intel.identity.game_match_models import GameIdentityMatchResolveRequest
from game_market_intel.identity.game_matches import GameIdentityMatchService
from game_market_intel.identity.service import IdentityResolverService
from game_market_intel.identity.transport import IdentityTransportTimeoutError
from game_market_intel.identity.wikidata import WikidataIdentityService
from game_market_intel.storage.postgresql.research_trial import ResearchTrialAdmission

if TYPE_CHECKING:
    import test_game_identity as igdb
    import test_game_identity_matches as fixtures
    from test_discovery_priority import QueryTransport
    from test_research_trial_transport import Admission
else:
    from tests.unit import test_game_identity as igdb
    from tests.unit import test_game_identity_matches as fixtures
    from tests.unit.test_discovery_priority import QueryTransport
    from tests.unit.test_research_trial_transport import Admission


@pytest.mark.parametrize("failure", ["none", "timeout", "cancel", "permission"])
def test_native_retrieval_has_one_durable_query_and_bounded_cleanup(
    failure: str,
) -> None:
    admission, raw = Admission(), QueryTransport()
    raw.games_response = igdb._json_response([igdb._game(215060)])
    if failure == "timeout":
        raw.query_error = IdentityTransportTimeoutError()
    elif failure == "cancel":
        raw.query_error = asyncio.CancelledError()
    elif failure == "permission":
        raw.games_response = igdb._json_response({}, 403)

    async def run() -> None:
        transport = TrialIdentityTransport(
            cast(ResearchTrialAdmission, admission),
            UUID(int=1),
            raw,
            isolate_provider_failures=True,
        )
        await transport.begin()
        service = GameIdentityMatchService(
            IdentityResolverService(transport, igdb._CREDENTIALS),
            cast(
                WikidataIdentityService,
                fixtures._FakeWikidataService(fixtures._wikidata_result()),
            ),
            igdb_only=True,
        )
        found = await service.resolve(
            GameIdentityMatchResolveRequest(game_name="刺客信条：幻景")
        )
        assert found.data.provider_statuses[1].status == (
            "completed"
            if failure == "none"
            else "canceled"
            if failure == "cancel"
            else "failed"
        )
        if failure != "none":
            assert found.data.matches == ()
        await transport.close()
        assert not transport.failure and transport.revoked
        assert transport.requests == 4

    asyncio.run(run())
    assert raw.calls == ["token", "validate", "query", "revoke"]
    assert len(raw.queries) == 1 and raw.queries[0].startswith("where id = 215060;")
    assert [
        (v["key"], v["maximum_bytes"])
        for action, v in admission.calls
        if action == "permit"
    ] == [("token", 8192), ("validate", 8192), ("games", 524288), ("revoke", 1024)]
    assert sum(action == "finish" for action, _ in admission.calls) == (
        1 if failure in {"timeout", "cancel"} else 0
    )
    assert admission.calls[-1] == ("close", {"failed": False})


@pytest.mark.parametrize("conflict", [False, True])
def test_live_cross_links_override_catalog_expectations(conflict: bool) -> None:
    raw = QueryTransport()
    row = igdb._game(215060, "Assassin's Creed Mirage")
    row["external_games"] = [
        {
            "uid": "Q1" if conflict else "Q113675008",
            "external_game_source": {"name": "Wikidata"},
        }
    ]
    raw.games_response = igdb._json_response([row])
    wiki = fixtures._FakeWikidataService(
        fixtures._wikidata_result(
            fixtures._wikidata_candidate("Q113675008", "Mirage", "video game"),
            *(
                (fixtures._wikidata_candidate("Q1", "Different Work", "video game"),)
                if conflict
                else ()
            ),
            match_enrichments=(
                fixtures._wikidata_enrichment(
                    "Q113675008", titles=("Mirage",), igdb_game_ids=("215060",)
                ),
            ),
        )
    )
    found = asyncio.run(
        GameIdentityMatchService(
            IdentityResolverService(raw, igdb._CREDENTIALS),
            cast(WikidataIdentityService, wiki),
        ).resolve(GameIdentityMatchResolveRequest(game_name="刺客信条幻景"))
    ).data
    if conflict:
        assert len(found.matches) == 3
        assert all(
            not match.capabilities.identity_selectable for match in found.matches
        )
        assert all(
            match.match_classification == "unresolved"
            and "one_to_many_identifier_ambiguity" in match.ambiguity_reason_codes
            for match in found.matches
        )
    else:
        assert len(found.matches) == 1
        assert found.matches[0].match_classification == "strong_match"


@pytest.mark.parametrize("failing_sink", [False, True])
def test_http_receipt_is_correlated_content_free_and_does_not_leak_context(
    failing_sink: bool,
) -> None:
    lines: list[str] = []
    raw = QueryTransport()
    raw.games_response = igdb._json_response([igdb._game(215060)])
    service = GameIdentityMatchService(
        IdentityResolverService(raw, igdb._CREDENTIALS),
        cast(WikidataIdentityService, fixtures._FakeWikidataService()),
        igdb_only=True,
    )
    app = FastAPI()

    def sink(line: str) -> None:
        lines.append(line)
        if failing_sink:
            raise RuntimeError("synthetic observer failure")

    app.add_middleware(RequestDiagnostics, sink=sink)

    @app.get("/api/v1/game-matches")
    async def endpoint() -> dict[str, int]:
        result = await service.resolve(
            GameIdentityMatchResolveRequest(game_name="刺客信条 幻景")
        )
        return {"count": len(result.data.matches)}

    with TestClient(app) as client:
        response = client.get("/api/v1/game-matches")
        assert response.status_code == 200 and response.json() == {"count": 1}
        request_id = response.headers["x-gml-request-id"]
    records = [json.loads(line) for line in lines]
    observed = [row for row in records if row["event"] == "identity_discovery"]
    assert len(observed) == 1 and observed[0]["request_id"] == request_id
    assert observed[0]["igdb_branch"] == "reviewed_title_id"
    assert observed[0]["normalized"] and observed[0]["reviewed_name_expansion"]
    assert observed[0]["retained_records"] == observed[0]["matches"] == 1
    assert observed[0]["conflicted_matches"] == 0
    assert all(
        text not in "".join(lines)
        for text in ("刺客", "215060", "synthetic-app-token", "synthetic-secret")
    )
    before = len(lines)
    emit_discovery({"outside_request": True})
    assert len(lines) == before
