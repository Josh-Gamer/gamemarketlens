from __future__ import annotations

import json
from typing import Any

from fastapi.testclient import TestClient

from game_market_intel.api.app import create_app
from game_market_intel.config import AppSettings
from game_market_intel.identity.wikidata_transport import WikidataHttpResponse

_PATH = "/api/game-identities/wikidata/resolve"


def _response(payload: Any, status_code: int = 200) -> WikidataHttpResponse:
    body = json.dumps(payload).encode("utf-8")
    return WikidataHttpResponse(
        status_code=status_code,
        content_type="application/json",
        content_length=str(len(body)),
        retry_after_present=False,
        body=body,
    )


def _item_claim(qid: str) -> dict[str, Any]:
    return {
        "rank": "normal",
        "mainsnak": {
            "snaktype": "value",
            "datavalue": {
                "type": "wikibase-entityid",
                "value": {
                    "entity-type": "item",
                    "id": qid,
                    "numeric-id": int(qid[1:]),
                },
            },
        },
    }


class FakeWikidataClient:
    def __init__(self) -> None:
        self.calls: list[str] = []
        self.search_response = _response({"search": [{"id": "Q4242"}]})
        self.entity_response = _response(
            {
                "entities": {
                    "Q4242": {
                        "id": "Q4242",
                        "type": "item",
                        "labels": {
                            "en": {
                                "language": "en",
                                "value": "Synthetic API Quest",
                            }
                        },
                        "descriptions": {
                            "en": {
                                "language": "en",
                                "value": "Synthetic integration candidate",
                            }
                        },
                        "aliases": {"en": []},
                        "claims": {"P31": [_item_claim("Q7889")]},
                    }
                }
            }
        )

    async def search_entities(
        self, game_name: str, language: str, *, timeout_seconds: float
    ) -> WikidataHttpResponse:
        assert game_name == "Synthetic API Quest"
        assert language == "en"
        assert 0 < timeout_seconds <= 5
        self.calls.append("search")
        return self.search_response

    async def get_entities(
        self, qids: tuple[str, ...], language: str, *, timeout_seconds: float
    ) -> WikidataHttpResponse:
        assert qids == ("Q4242",)
        assert language == "en"
        assert 0 < timeout_seconds <= 7
        self.calls.append("entities")
        return self.entity_response

    async def get_related_labels(
        self, qids: tuple[str, ...], language: str, *, timeout_seconds: float
    ) -> WikidataHttpResponse:
        raise AssertionError("No related-label call is required for this fixture")


def _client(fake: FakeWikidataClient) -> TestClient:
    return TestClient(
        create_app(
            settings=AppSettings(GMI_PROVIDER="mock"),
            wikidata_identity_client=fake,
        )
    )


def test_explicit_wikidata_route_returns_strict_non_evidence_envelope() -> None:
    fake = FakeWikidataClient()

    response = _client(fake).post(
        _PATH,
        json={"game_name": "Synthetic API Quest"},
    )

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    payload = response.json()
    assert set(payload) == {"data", "warnings", "errors"}
    assert payload["warnings"] == []
    assert payload["errors"] == []
    assert payload["data"] == {
        "operation": "wikidata_identity_resolve",
        "provider": "wikidata",
        "request_mode": "name",
        "requested_language": "en",
        "candidates": [
            {
                "candidate_id": payload["data"]["candidates"][0]["candidate_id"],
                "source": "wikidata",
                "wikidata_id": "Q4242",
                "canonical_title": "Synthetic API Quest",
                "alternative_titles": [],
                "description": "Synthetic integration candidate",
                "entity_class": "video_game",
                "developer_names": [],
                "publisher_names": [],
                "platforms": [],
                "publication_dates": [],
                "official_website": None,
                "steam_app_ids": [],
                "match_reasons": [
                    "Exact canonical-title match",
                    "Wikidata search result",
                ],
                "ambiguity_notes": [],
                "identity_provenance": {
                    "provider": "wikidata",
                    "wikidata_id": "Q4242",
                    "entity_url": "https://www.wikidata.org/wiki/Q4242",
                },
                "requires_confirmation": True,
            }
        ],
        "attribution": {
            "source": "Wikidata",
            "information_url": "https://www.wikidata.org/",
            "license": "CC0",
        },
    }
    assert payload["data"]["candidates"][0]["candidate_id"].startswith("wdc-")
    assert fake.calls == ["search", "entities"]


def test_strict_request_and_query_fail_before_any_wikidata_call() -> None:
    for body in (
        {},
        {"game_name": ""},
        {"game_name": "Quest", "language": "bad tag"},
        {"game_name": "Quest", "extra": True},
    ):
        fake = FakeWikidataClient()
        response = _client(fake).post(_PATH, json=body)
        assert response.status_code == 400
        assert response.headers["cache-control"] == "no-store"
        assert response.json()["errors"][0]["category"] == "identity_input"
        assert fake.calls == []

    fake = FakeWikidataClient()
    response = _client(fake).post(
        f"{_PATH}?fallback=true",
        json={"game_name": "Quest"},
    )
    assert response.status_code == 400
    assert response.json()["errors"][0]["category"] == "identity_input"
    assert fake.calls == []


def test_framework_method_error_is_no_store() -> None:
    fake = FakeWikidataClient()

    response = _client(fake).get(_PATH)

    assert response.status_code == 405
    assert response.headers["cache-control"] == "no-store"
    assert fake.calls == []


def test_igdb_failure_never_invokes_wikidata_implicitly() -> None:
    fake = FakeWikidataClient()
    client = _client(fake)

    response = client.post(
        "/api/game-identities/resolve",
        json={"mode": "name", "game_name": "Synthetic API Quest"},
    )

    assert response.status_code in {200, 503}
    assert response.json()["data"] is None or (
        response.json()["data"]["provider"] == "igdb"
    )
    assert fake.calls == []


def test_health_reports_separate_wikidata_capability() -> None:
    fake = FakeWikidataClient()

    capabilities = _client(fake).get("/api/health").json()["data"]["capabilities"]

    assert "game_identity_resolve" in capabilities
    assert "wikidata_identity_resolve" in capabilities
    assert capabilities.index("wikidata_identity_resolve") == (
        capabilities.index("game_identity_resolve") + 1
    )
    assert fake.calls == []
