from __future__ import annotations

import json
from importlib import import_module
from typing import Any, cast

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from game_market_intel.api.app import create_app
from game_market_intel.identity.game_match_models import GameIdentityMatchResolveRequest
from game_market_intel.identity.game_matches import (
    GameIdentityMatchService,
    GameIdentityMatchServiceError,
)
from game_market_intel.identity.igdb import IGDB_FIELDS
from game_market_intel.identity.models import (
    IdentityAttribution,
    IdentityCandidate,
    IdentityExternalId,
    IdentityProvenance,
    IdentityReleaseContext,
    IdentityResolveData,
    IdentityVersionContext,
)
from game_market_intel.identity.service import (
    IdentityCredentials,
    IdentityResolverService,
    IdentityServiceError,
    IdentityServiceResult,
)
from game_market_intel.identity.transport import IdentityHttpResponse
from game_market_intel.identity.wikidata import (
    WikidataIdentityService,
    WikidataIdentityServiceError,
    WikidataIdentityServiceResult,
    WikidataIdentityServiceWarning,
    WikidataMatchEnrichment,
    WikidataMatchEnrichmentProjectionFailureCount,
    WikidataMatchEnrichmentServiceFailure,
)
from game_market_intel.identity.wikidata_models import (
    WikidataIdentityAttribution,
    WikidataIdentityCandidate,
    WikidataIdentityProvenance,
    WikidataIdentityResolveData,
)

_PATH = "/api/game-identities/matches/resolve"
_APP_MODULE = import_module("game_market_intel.api.app")


def _igdb_result() -> IdentityServiceResult:
    return IdentityServiceResult(
        data=IdentityResolveData(
            request_mode="name",
            candidates=(
                IdentityCandidate(
                    candidate_id="idc-000000000101",
                    source_game_id=101,
                    canonical_title="Synthetic Lantern",
                    alternative_titles=("Project Lantern",),
                    localized_titles=(),
                    entity_class="main/base game",
                    entity_status="released",
                    version_or_parent_context=IdentityVersionContext(),
                    developer_names=("Synthetic Studio",),
                    publisher_names=("Synthetic Publisher",),
                    platforms=("PC",),
                    release_context=IdentityReleaseContext(
                        first_release_date=1_700_000_000,
                        releases=(),
                    ),
                    external_ids=(IdentityExternalId(source="Wikidata", uid="Q101"),),
                    identity_provenance=IdentityProvenance(
                        source_game_id=101,
                        entity_url="https://www.igdb.com/games/synthetic-lantern",
                    ),
                    match_reasons=(),
                    ambiguity_notes=(),
                ),
            ),
            attribution=IdentityAttribution(),
        )
    )


def _wikidata_result(
    *,
    requested_language: str = "en-US",
    description: str = "video game",
    match_enrichments: tuple[WikidataMatchEnrichment, ...] = (),
    warnings: tuple[WikidataIdentityServiceWarning, ...] = (),
    projection_failure_counts: tuple[
        WikidataMatchEnrichmentProjectionFailureCount, ...
    ] = (),
    service_failure: WikidataMatchEnrichmentServiceFailure | None = None,
) -> WikidataIdentityServiceResult:
    return WikidataIdentityServiceResult(
        data=WikidataIdentityResolveData(
            requested_language=requested_language,
            candidates=(
                WikidataIdentityCandidate(
                    candidate_id="wdc-000000000101",
                    wikidata_id="Q101",
                    display_title="Synthetic Lantern",
                    description=description,
                    identity_provenance=WikidataIdentityProvenance(
                        wikidata_id="Q101",
                        entity_url="https://www.wikidata.org/wiki/Q101",
                    ),
                ),
            ),
            attribution=WikidataIdentityAttribution(),
        ),
        warnings=warnings,
        match_enrichments=match_enrichments,
        match_enrichment_projection_failure_counts=projection_failure_counts,
        match_enrichment_service_failure=service_failure,
    )


def _empty_igdb_result() -> IdentityServiceResult:
    return IdentityServiceResult(
        data=IdentityResolveData(
            request_mode="name",
            candidates=(),
            attribution=IdentityAttribution(),
        )
    )


def _json_response(payload: Any) -> IdentityHttpResponse:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    return IdentityHttpResponse(
        status_code=200,
        content_type="application/json",
        content_length=str(len(body)),
        body=body,
    )


def _external_games(count: int) -> list[dict[str, Any]]:
    return [
        {
            "id": 9_800_000 + index,
            "uid": f"synthetic-aggregate-external-{index:02d}",
            "name": f"Synthetic Aggregate External {index:02d}",
            "external_game_source": {
                "id": 9_801_001,
                "name": "Synthetic Aggregate Registry",
            },
        }
        for index in range(count)
    ]


def _aggregate_games_payload(external_games_count: int) -> list[dict[str, Any]]:
    games = [
        {
            "id": 9_810_000 + index,
            "name": f"Synthetic Orbit {index:02d}",
            "game_type": {"id": 0, "type": "Main Game"},
            "game_status": {"id": 0, "status": "Released"},
        }
        for index in range(18)
    ]
    games[3]["external_games"] = _external_games(external_games_count)
    return games


class _FakeIgdbTransport:
    def __init__(self, games_payload: list[dict[str, Any]]) -> None:
        self.games_payload = games_payload
        self.calls: list[str] = []

    async def acquire_app_token(
        self,
        client_id: str,
        client_secret: str,
        *,
        timeout_seconds: float,
    ) -> IdentityHttpResponse:
        assert client_id == "synthetic-aggregate-client"
        assert client_secret == "synthetic-aggregate-secret"
        assert timeout_seconds > 0
        self.calls.append("token")
        return _json_response(
            {
                "access_token": "synthetic-aggregate-token",
                "expires_in": 3600,
                "token_type": "bearer",
            }
        )

    async def validate_app_token(
        self,
        token: str,
        *,
        timeout_seconds: float,
    ) -> IdentityHttpResponse:
        assert token == "synthetic-aggregate-token"
        assert timeout_seconds > 0
        self.calls.append("validate")
        return _json_response(
            {
                "client_id": "synthetic-aggregate-client",
                "scopes": [],
                "expires_in": 3600,
            }
        )

    async def query_games(
        self,
        client_id: str,
        token: str,
        query: str,
        *,
        timeout_seconds: float,
    ) -> IdentityHttpResponse:
        assert client_id == "synthetic-aggregate-client"
        assert token == "synthetic-aggregate-token"
        assert query.count(f"fields {IGDB_FIELDS};") == 1
        assert query.endswith("limit 20;")
        assert timeout_seconds > 0
        self.calls.append("query")
        return _json_response(self.games_payload)

    async def revoke_app_token(
        self,
        client_id: str,
        token: str,
        *,
        timeout_seconds: float,
    ) -> IdentityHttpResponse:
        assert client_id == "synthetic-aggregate-client"
        assert token == "synthetic-aggregate-token"
        assert timeout_seconds > 0
        self.calls.append("revoke")
        return IdentityHttpResponse(200, None, "0", b"")


def _real_igdb_service(transport: _FakeIgdbTransport) -> IdentityResolverService:
    return IdentityResolverService(
        transport,
        IdentityCredentials(
            client_id="synthetic-aggregate-client",
            client_secret="synthetic-aggregate-secret",
        ),
        utc_clock=lambda: 1_800_000_000.0,
    )


class _FakeIgdb:
    def __init__(
        self,
        result: IdentityServiceResult | None = None,
        error: IdentityServiceError | None = None,
    ) -> None:
        self.result = result
        self.error = error
        self.calls = 0
        self.requests: list[object] = []

    async def resolve(self, request: object) -> IdentityServiceResult:
        self.calls += 1
        self.requests.append(request)
        if self.error is not None:
            raise self.error
        assert self.result is not None
        return self.result


class _FakeWikidata:
    def __init__(
        self,
        result: WikidataIdentityServiceResult | None = None,
        error: WikidataIdentityServiceError | None = None,
    ) -> None:
        self.result = result
        self.error = error
        self.calls = 0
        self.requests: list[object] = []

    async def resolve_for_matching(
        self, request: object
    ) -> WikidataIdentityServiceResult:
        self.calls += 1
        self.requests.append(request)
        if self.error is not None:
            raise self.error
        assert self.result is not None
        return self.result


class _BusyMatchService:
    async def resolve(self, _request: GameIdentityMatchResolveRequest) -> object:
        raise GameIdentityMatchServiceError(
            "identity_busy",
            "Another provider-neutral game match search is active.",
            409,
        )


def _client(
    igdb: IdentityResolverService | _FakeIgdb,
    wikidata: _FakeWikidata,
) -> TestClient:
    return TestClient(
        create_app(
            identity_service=cast(IdentityResolverService, igdb),
            wikidata_identity_service=cast(WikidataIdentityService, wikidata),
        )
    )


def test_strong_match_route_reuses_injected_provider_services_once() -> None:
    igdb = _FakeIgdb(_igdb_result())
    wikidata = _FakeWikidata(_wikidata_result())
    with _client(igdb, wikidata) as client:
        response = client.post(
            _PATH,
            json={
                "game_name": " Synthetic Lantern ",
                "language": "EN-us",
                "platform": "PC",
            },
        )
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert len(response.content) <= 512 * 1024
    payload = response.json()
    assert set(payload) == {"data", "warnings", "errors"}
    assert payload["warnings"] == []
    assert payload["errors"] == []
    data = payload["data"]
    assert set(data) == {
        "operation",
        "request_mode",
        "aggregation_revision",
        "requested_name",
        "requested_language",
        "provider_statuses",
        "provider_records",
        "matches",
        "relations",
        "metadata",
    }
    assert data["operation"] == "game_identity_match_resolve"
    assert data["requested_name"] == "Synthetic Lantern"
    assert data["requested_language"] == "en-US"
    assert [status["provider"] for status in data["provider_statuses"]] == [
        "wikidata",
        "igdb",
    ]
    assert data["matches"][0]["match_classification"] == "strong_match"
    assert data["metadata"] == {
        "aggregation_mode": "deterministic_only",
        "agent_call_count": 0,
        "report_request_count": 0,
        "report_generated": False,
        "evidence_created": False,
        "raw_provider_payload_retained": False,
        "persistence": "none",
        "provider_order": ["wikidata", "igdb"],
    }
    assert igdb.calls == wikidata.calls == 1
    igdb_request = igdb.requests[0]
    wikidata_request = wikidata.requests[0]
    assert getattr(igdb_request, "mode") == "name"
    assert getattr(igdb_request, "language") == "en-US"
    assert getattr(wikidata_request, "language") == "en-US"


def test_route_publishes_provenance_backed_wikidata_match_enrichment() -> None:
    igdb = _FakeIgdb(_igdb_result())
    wikidata = _FakeWikidata(
        _wikidata_result(
            match_enrichments=(
                WikidataMatchEnrichment(
                    wikidata_id="Q101",
                    titles=("Synthetic Lantern", "Synthetic Lantern Remake"),
                    first_release_year=2023,
                    entity_class="video game",
                    is_video_game=True,
                    igdb_game_ids=("101",),
                ),
            )
        )
    )
    with _client(igdb, wikidata) as client:
        response = client.post(
            _PATH,
            json={"game_name": "Synthetic Lantern", "language": "en-US"},
        )

    assert response.status_code == 200
    data = response.json()["data"]
    record = next(
        value for value in data["provider_records"] if value["provider"] == "wikidata"
    )
    assert record["aliases"] == ["Synthetic Lantern Remake"]
    assert record["first_release_year"] == 2023
    assert record["entity_class"] == "video game"
    assert record["game_likeness"] == "likely_game"
    assert record["external_identifiers"] == [
        {"source": "IGDB", "uid": "101", "name": None}
    ]
    assert record["provenance"]["projection_mode"] == "bounded_match_enrichment"
    assert data["matches"][0]["match_reason_codes"] == [
        "exact_shared_wikidata_identifier",
        "exact_shared_igdb_identifier",
    ]


def test_aggregate_keeps_bounded_igdb_and_wikidata_records_separate() -> None:
    transport = _FakeIgdbTransport(_aggregate_games_payload(40))
    wikidata = _FakeWikidata(_wikidata_result())
    with _client(_real_igdb_service(transport), wikidata) as client:
        response = client.post(
            _PATH,
            json={"game_name": "Synthetic Orbit 03", "language": "en-US"},
        )

    assert response.status_code == 200
    payload = response.json()
    assert set(payload) == {"data", "warnings", "errors"}
    assert payload["warnings"] == []
    assert payload["errors"] == []
    data = payload["data"]
    assert [status["status"] for status in data["provider_statuses"]] == [
        "completed",
        "completed",
    ]
    assert [record["provider"] for record in data["provider_records"]].count(
        "wikidata"
    ) == 1
    assert [record["provider"] for record in data["provider_records"]].count(
        "igdb"
    ) == 5
    diagnosed = next(
        record
        for record in data["provider_records"]
        if record["provider"] == "igdb" and record["provider_record_id"] == 9_810_003
    )
    assert [item["uid"] for item in diagnosed["external_identifiers"]] == [
        f"synthetic-aggregate-external-{index:02d}" for index in range(12)
    ]
    assert any(
        record["provider"] == "wikidata" and record["provider_record_id"] == "Q101"
        for record in data["provider_records"]
    )
    assert all(len(match["member_record_ids"]) == 1 for match in data["matches"])
    assert transport.calls == ["token", "validate", "query", "revoke"]
    assert wikidata.calls == 1


def test_aggregate_preserves_wikidata_when_igdb_external_games_exceed_cap() -> None:
    transport = _FakeIgdbTransport(_aggregate_games_payload(65))
    wikidata = _FakeWikidata(_wikidata_result())
    with _client(_real_igdb_service(transport), wikidata) as client:
        response = client.post(
            _PATH,
            json={"game_name": "Synthetic Orbit 03", "language": "en-US"},
        )

    assert response.status_code == 200
    payload = response.json()
    assert set(payload) == {"data", "warnings", "errors"}
    assert payload["errors"] == []
    assert [status["status"] for status in payload["data"]["provider_statuses"]] == [
        "completed",
        "failed",
    ]
    assert payload["data"]["provider_statuses"][1]["error_category"] == (
        "identity_response_invalid"
    )
    assert [record["provider"] for record in payload["data"]["provider_records"]] == [
        "wikidata"
    ]
    assert payload["data"]["matches"]
    assert payload["data"]["matches"][0]["capabilities"][
        "source_coverage_available"
    ] == ["wikidata"]
    assert payload["data"]["matches"][0]["capabilities"]["identity_selectable"] is True
    assert [warning["category"] for warning in payload["warnings"]] == [
        "identity_partial",
        "identity_provider_failure_count",
    ]
    assert all(
        set(warning) == {"category", "message"} for warning in payload["warnings"]
    )
    assert "synthetic-aggregate-external-64" not in response.text
    assert transport.calls == ["token", "validate", "query", "revoke"]
    assert wikidata.calls == 1


def test_zh_hans_game_description_is_selectable_without_public_shape_change() -> None:
    igdb = _FakeIgdb(_empty_igdb_result())
    wikidata = _FakeWikidata(
        _wikidata_result(
            requested_language="zh-Hans",
            description="一款动作冒险视频游戏",
        )
    )
    with _client(igdb, wikidata) as client:
        response = client.post(
            _PATH,
            json={"game_name": "Synthetic Lantern", "language": "zh-Hans"},
        )
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    payload = response.json()
    assert set(payload) == {"data", "warnings", "errors"}
    assert payload["warnings"] == [
        {
            "category": "identity_partial",
            "message": "The result contains partial provider identity coverage.",
        }
    ]
    assert payload["errors"] == []
    data = payload["data"]
    assert data["requested_language"] == "zh-Hans"
    assert [status["status"] for status in data["provider_statuses"]] == [
        "completed",
        "empty",
    ]
    record = data["provider_records"][0]
    assert record["game_likeness"] == "likely_game"
    assert record["game_likeness_reason_code"] == (
        "wikidata_high_precision_game_phrase"
    )
    match = data["matches"][0]
    assert match["match_classification"] == "single_source"
    assert match["capabilities"]["identity_selectable"] is True
    assert match["capabilities"]["source_coverage_available"] == ["wikidata"]
    assert igdb.calls == wikidata.calls == 1


def test_internal_projection_failure_counts_never_cross_aggregate_api_boundary() -> (
    None
):
    igdb = _FakeIgdb(_empty_igdb_result())
    wikidata = _FakeWikidata(
        _wikidata_result(
            warnings=(
                WikidataIdentityServiceWarning(
                    "identity_partial",
                    "PRIVATE_SYNTHETIC_TITLE https://private.invalid/value",
                ),
            ),
            projection_failure_counts=(
                WikidataMatchEnrichmentProjectionFailureCount(
                    stage="publication_date_claims",
                    omitted_entity_count=1,
                ),
            ),
            service_failure=WikidataMatchEnrichmentServiceFailure(
                stage="match_enrichment_envelope",
                error_category="identity_response_invalid",
                envelope_reason="unexpected_top_level_member",
            ),
        )
    )
    with _client(igdb, wikidata) as client:
        response = client.post(
            _PATH,
            json={"game_name": "Synthetic Lantern", "language": "en-US"},
        )

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    payload = response.json()
    assert set(payload) == {"data", "warnings", "errors"}
    assert set(payload["data"]) == {
        "operation",
        "request_mode",
        "aggregation_revision",
        "requested_name",
        "requested_language",
        "provider_statuses",
        "provider_records",
        "matches",
        "relations",
        "metadata",
    }
    record = payload["data"]["provider_records"][0]
    assert set(record) == {
        "record_id",
        "provider",
        "provider_record_id",
        "source_candidate_id",
        "display_title",
        "aliases",
        "localized_titles",
        "entity_url",
        "description",
        "first_release_year",
        "developers",
        "publishers",
        "platforms",
        "entity_class",
        "entity_status",
        "external_identifiers",
        "provider_relation_context",
        "provider_order",
        "game_likeness",
        "game_likeness_reason_code",
        "provenance",
    }
    assert [warning["category"] for warning in payload["warnings"]] == [
        "identity_partial"
    ]
    assert all(
        set(warning) == {"category", "message"} for warning in payload["warnings"]
    )
    assert payload["errors"] == []
    for forbidden in (
        "publication_date_claims",
        "omitted_entity_count",
        "match_enrichment_projection_failure_counts",
        "WikidataMatchEnrichmentProjectionFailureCount",
        "match_enrichment_envelope",
        "match_enrichment_service_failure",
        "WikidataMatchEnrichmentServiceFailure",
        "envelope_reason",
        "unexpected_top_level_member",
        "PRIVATE_SYNTHETIC_TITLE",
        "https://private.invalid/value",
    ):
        assert forbidden not in response.text
    assert igdb.calls == wikidata.calls == 1


def test_partial_and_all_failed_provider_attempts_still_return_http_200_data() -> None:
    partial_igdb = _FakeIgdb(
        error=IdentityServiceError(
            "identity_configuration",
            "private configuration detail",
            503,
        )
    )
    with _client(partial_igdb, _FakeWikidata(_wikidata_result())) as client:
        partial = client.post(
            _PATH, json={"game_name": "Synthetic Lantern", "language": "en-US"}
        )
    assert partial.status_code == 200
    assert partial.json()["errors"] == []
    assert [item["status"] for item in partial.json()["data"]["provider_statuses"]] == [
        "completed",
        "unavailable",
    ]
    assert "private configuration detail" not in partial.text

    with _client(
        _FakeIgdb(error=IdentityServiceError("identity_upstream", "private", 503)),
        _FakeWikidata(
            error=WikidataIdentityServiceError("identity_timeout", "private", 503)
        ),
    ) as client:
        failed = client.post(_PATH, json={"game_name": "Synthetic Lantern"})
    assert failed.status_code == 200
    assert failed.json()["errors"] == []
    assert failed.json()["data"]["provider_records"] == []
    assert failed.json()["data"]["matches"] == []
    assert [warning["category"] for warning in failed.json()["warnings"]] == [
        "identity_provider_failure_count"
    ]
    assert "identity_no_matches" not in failed.text


@pytest.mark.parametrize(
    ("category", "message", "required", "forbidden"),
    [
        (
            "identity_upstream",
            "IGDB could not obtain a trusted upstream token issuance response. No "
            "retry was attempted. Restart the backend process before another lookup. "
            "Restart does not prove that an uncertain upstream token was revoked or "
            "expired.",
            "Restart the backend process before another lookup",
            "authentication",
        ),
        (
            "identity_authentication",
            "The identity provider rejected the backend authentication request.",
            "rejected the backend authentication request",
            "network",
        ),
        (
            "identity_cleanup_uncertain",
            "Game identity lookup is disabled because token issuance or cleanup could "
            "not be confirmed safely. Restart the backend process before another "
            "lookup. Restart does not prove that an uncertain upstream token was "
            "revoked or expired.",
            "token issuance or cleanup",
            "synthetic private",
        ),
    ],
)
def test_api_preserves_fixed_igdb_recovery_guidance_without_shape_change(
    category: str,
    message: str,
    required: str,
    forbidden: str,
) -> None:
    with _client(
        _FakeIgdb(error=IdentityServiceError(cast(Any, category), message, 503)),
        _FakeWikidata(_wikidata_result()),
    ) as client:
        response = client.post(
            _PATH,
            json={"game_name": "Synthetic Lantern", "language": "en-US"},
        )
    assert response.status_code == 200
    payload = response.json()
    assert set(payload) == {"data", "warnings", "errors"}
    assert payload["errors"] == []
    statuses = payload["data"]["provider_statuses"]
    assert [status["provider"] for status in statuses] == ["wikidata", "igdb"]
    assert statuses[1]["error_category"] == category
    assert statuses[1]["message"] == f"IGDB: {message}"
    assert required in response.text
    assert forbidden.casefold() not in statuses[1]["message"].casefold()
    assert "Igdb" not in response.text
    assert payload["data"]["matches"]
    assert [warning["category"] for warning in payload["warnings"]] == [
        "identity_partial",
        "identity_provider_failure_count",
    ]


def test_strict_request_query_and_body_fail_with_safe_identity_input() -> None:
    igdb = _FakeIgdb(_igdb_result())
    wikidata = _FakeWikidata(_wikidata_result())
    invalid_bodies = [
        {"game_name": "Synthetic", "extra": True},
        {"game_name": ""},
        {"game_name": "Synthetic", "igdb_id": 101},
        {"game_name": "Synthetic", "qid": "Q101"},
        {"game_name": "Synthetic", "provider": "igdb"},
    ]
    with _client(igdb, wikidata) as client:
        responses = [client.post(_PATH, json=body) for body in invalid_bodies]
        responses.append(
            client.post(f"{_PATH}?provider=igdb", json={"game_name": "Synthetic"})
        )
    assert all(response.status_code == 400 for response in responses)
    assert all(
        response.json()["errors"][0]["category"] == "identity_input"
        for response in responses
    )
    assert igdb.calls == wikidata.calls == 0


def test_health_and_fastapi_inventory_add_exactly_one_g11a_operation() -> None:
    backend = create_app()
    method_paths = {
        (method, route.path)
        for route in backend.routes
        if isinstance(route, APIRoute) and route.path.startswith("/api/")
        for method in route.methods or set()
    }
    assert len(method_paths) == 30
    assert ("POST", _PATH) in method_paths
    assert sum(path == _PATH for _, path in method_paths) == 1
    with TestClient(backend) as client:
        health = client.get("/api/health")
    assert health.status_code == 200
    capabilities = health.json()["data"]["capabilities"]
    assert len(capabilities) == 30
    assert "game_identity_match_resolve" in capabilities
    assert backend.openapi_url is None


def test_aggregate_busy_maps_to_safe_http_409() -> None:
    backend = create_app(
        game_identity_match_service=cast(GameIdentityMatchService, _BusyMatchService())
    )
    with TestClient(backend) as client:
        response = client.post(_PATH, json={"game_name": "Synthetic Lantern"})
    assert response.status_code == 409
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {
        "data": None,
        "warnings": [],
        "errors": [
            {
                "category": "identity_busy",
                "message": "Another provider-neutral game match search is active.",
                "field": None,
            }
        ],
    }


def test_success_envelope_size_cap_fails_closed_without_truncation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(_APP_MODULE, "MAX_GAME_IDENTITY_MATCH_RESPONSE_BYTES", 1)
    with _client(
        _FakeIgdb(_igdb_result()), _FakeWikidata(_wikidata_result())
    ) as client:
        response = client.post(
            _PATH,
            json={"game_name": "Synthetic Lantern", "language": "en-US"},
        )
    assert response.status_code == 502
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["data"] is None
    assert response.json()["errors"][0]["category"] == "identity_response_invalid"
    assert "provider_records" not in response.text
