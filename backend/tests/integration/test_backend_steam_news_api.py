from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from httpx2 import Response

from game_market_intel.api.app import create_app
from game_market_intel.config import load_settings
from game_market_intel.sources import steam_news

_PATH = "/api/source-candidates/steam-news/fetch"
_FETCHED_AT = "2026-07-26T18:00:00Z"

type _SteamNewsAction = steam_news.SteamNewsHttpResponse | Exception


def _CLOCK() -> datetime:
    return datetime(2026, 7, 26, 18, 0, tzinfo=UTC)


def _item(app_id: int, gid: str = "gid-1", **overrides: Any) -> dict[str, Any]:
    item: dict[str, Any] = {
        "gid": gid,
        "title": "Patch notes",
        "url": f"https://store.steampowered.com/news/app/{app_id}/view/1",
        "is_external_url": False,
        "contents": "[b]Update[/b]",
        "feedlabel": "Community Announcements",
        "date": 1_700_000_000,
        "feedname": "steam_community_announcements",
        "appid": app_id,
        "tags": ["patchnotes"],
        "author": "discarded",
        "feed_type": 1,
        "unexpected": "discarded",
    }
    item.update(overrides)
    return item


def _response(
    app_id: int,
    items: list[dict[str, Any]] | None = None,
    *,
    status_code: int = 200,
    body: bytes | None = None,
) -> steam_news.SteamNewsHttpResponse:
    payload = {
        "appnews": {
            "appid": app_id,
            "newsitems": items if items is not None else [_item(app_id)],
        }
    }
    raw = body if body is not None else json.dumps(payload).encode("utf-8")
    return steam_news.SteamNewsHttpResponse(
        status_code=status_code,
        content_type="application/json; charset=utf-8",
        content_length=str(len(raw)),
        body=raw,
    )


class _FakeClient:
    def __init__(self, actions: dict[int, _SteamNewsAction]) -> None:
        self.actions = actions
        self.calls: list[int] = []

    async def fetch_news(self, app_id: int) -> steam_news.SteamNewsHttpResponse:
        self.calls.append(app_id)
        action = self.actions[app_id]
        if isinstance(action, Exception):
            raise action
        return action


def _client(fake: _FakeClient, *, raise_server_exceptions: bool = True) -> TestClient:
    app = create_app(
        surface="legacy_workbench",
        settings=load_settings(env_file=None),
        steam_news_client=fake,
        steam_news_clock=_CLOCK,
    )
    return TestClient(app, raise_server_exceptions=raise_server_exceptions)


def _assert_envelope(response: Response) -> dict[str, Any]:
    assert response.headers["cache-control"] == "no-store"
    payload = response.json()
    assert isinstance(payload, dict)
    assert set(payload) == {"data", "warnings", "errors"}
    assert isinstance(payload["warnings"], list)
    assert isinstance(payload["errors"], list)
    return cast(dict[str, Any], payload)


def test_success_contract_discards_unapproved_fields_and_is_not_cached() -> None:
    fake = _FakeClient({440: _response(440)})
    response = _client(fake).post(_PATH, json={"app_ids": [440]})

    assert response.status_code == 200
    payload = _assert_envelope(response)
    assert payload["warnings"] == []
    assert payload["errors"] == []
    assert fake.calls == [440]
    assert payload["data"] == {
        "operation": "steam_news_candidate_fetch",
        "source_contract": "steam_news_candidate_v1",
        "requested_app_ids": [440],
        "fetched_at_utc": _FETCHED_AT,
        "app_results": [
            {
                "app_id": 440,
                "candidate_count": 1,
                "candidates": [
                    {
                        "candidate_id": "steam-news-440-1",
                        "source_contract": "steam_news_candidate_v1",
                        "source_family": "official_steam_news",
                        "collection_method": "official_public_api",
                        "app_id": 440,
                        "news_gid": "gid-1",
                        "title": "Patch notes",
                        "source_url": (
                            "https://store.steampowered.com/news/app/440/view/1"
                        ),
                        "is_external_url": False,
                        "feed_label": "Community Announcements",
                        "feed_name": "steam_community_announcements",
                        "published_at_unix": 1_700_000_000,
                        "published_at_utc": "2023-11-14T22:13:20Z",
                        "fetched_at_utc": _FETCHED_AT,
                        "source_excerpt": "[b]Update[/b]",
                        "tags": ["patchnotes"],
                    }
                ],
            }
        ],
        "total_candidate_count": 1,
    }
    serialized = response.text.lower()
    assert "author" not in serialized
    assert "feed_type" not in serialized
    assert "unexpected" not in serialized


def test_partial_validated_response_keeps_gapped_ordinals_and_safe_warning() -> None:
    fake = _FakeClient(
        {
            440: _response(
                440,
                [
                    {"appid": 570, "title": "foreign title", "contents": "secret"},
                    _item(440, "matching", contents="x" * 1_203),
                ],
            )
        }
    )
    response = _client(fake).post(_PATH, json={"app_ids": [440]})

    assert response.status_code == 200
    payload = _assert_envelope(response)
    assert payload["errors"] == []
    assert payload["warnings"] == [
        {
            "category": "source_partial",
            "message": (
                "Steam News returned a partial validated result for AppID 440: "
                "1 item was excluded because it belonged to another AppID; "
                "1 excerpt was shortened to the display-safe limit."
            ),
        }
    ]
    candidate = payload["data"]["app_results"][0]["candidates"][0]
    assert candidate["candidate_id"] == "steam-news-440-2"
    assert candidate["source_excerpt"] == "x" * 1_200
    assert len(candidate["source_excerpt"].encode("utf-8")) == 1_200
    for forbidden in ("570", "foreign title", "secret", "matching"):
        assert forbidden not in json.dumps(payload["warnings"])


def test_all_mismatched_items_return_invalid_response_with_null_data() -> None:
    fake = _FakeClient({440: _response(440, [{"appid": 570}, {"appid": 730}])})
    response = _client(fake).post(_PATH, json={"app_ids": [440]})

    assert response.status_code == 502
    payload = _assert_envelope(response)
    assert payload["data"] is None
    assert payload["warnings"] == []
    assert payload["errors"] == [
        {
            "category": "source_response_invalid",
            "message": "Steam News returned an invalid response for AppID 440.",
            "field": "app_ids[0]",
        }
    ]


def test_partial_success_preserves_request_order_and_safe_error() -> None:
    fake = _FakeClient(
        {
            440: _response(440, [_item(440, "first")]),
            570: _response(570, status_code=429),
            730: _response(730, [_item(730, "third")]),
        }
    )
    response = _client(fake).post(_PATH, json={"app_ids": [440, 570, 730]})

    assert response.status_code == 200
    payload = _assert_envelope(response)
    assert payload["data"]["requested_app_ids"] == [440, 570, 730]
    assert [group["app_id"] for group in payload["data"]["app_results"]] == [
        440,
        730,
    ]
    assert payload["data"]["total_candidate_count"] == 2
    assert payload["warnings"] == []
    assert payload["errors"] == [
        {
            "category": "source_rate_limited",
            "message": "Steam News rate-limited AppID 570.",
            "field": "app_ids[1]",
        }
    ]
    assert sorted(fake.calls) == [440, 570, 730]


def test_valid_empty_group_is_a_success_warning() -> None:
    fake = _FakeClient({440: _response(440, [])})
    response = _client(fake).post(_PATH, json={"app_ids": [440]})

    assert response.status_code == 200
    payload = _assert_envelope(response)
    assert payload["data"]["total_candidate_count"] == 0
    assert payload["data"]["app_results"] == [
        {"app_id": 440, "candidate_count": 0, "candidates": []}
    ]
    assert payload["warnings"] == [
        {
            "category": "source_empty",
            "message": "Steam News returned no items for AppID 440.",
        }
    ]
    assert payload["errors"] == []


@pytest.mark.parametrize(
    ("actions", "expected_status", "expected_categories"),
    [
        ({440: _response(440, status_code=429)}, 429, ["source_rate_limited"]),
        ({440: steam_news.SteamNewsTimeoutError()}, 504, ["source_timeout"]),
        ({440: _response(440, status_code=500)}, 502, ["source_upstream"]),
        (
            {440: _response(440, body=b"private raw response")},
            502,
            ["source_response_invalid"],
        ),
        (
            {
                440: _response(440, status_code=429),
                570: steam_news.SteamNewsTimeoutError("private timeout"),
            },
            502,
            ["source_rate_limited", "source_timeout"],
        ),
    ],
)
def test_all_failed_responses_map_status_and_never_leak_upstream_details(
    actions: dict[int, _SteamNewsAction],
    expected_status: int,
    expected_categories: list[str],
) -> None:
    fake = _FakeClient(actions)
    response = _client(fake).post(_PATH, json={"app_ids": list(actions)})

    assert response.status_code == expected_status
    payload = _assert_envelope(response)
    assert payload["data"] is None
    assert payload["warnings"] == []
    assert [error["category"] for error in payload["errors"]] == expected_categories
    serialized = response.text.lower()
    for forbidden in (
        "private raw response",
        "private timeout",
        "traceback",
        "httpx",
        "c:\\users",
        "token",
        "secret",
    ):
        assert forbidden not in serialized


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"app_ids": []},
        {"app_ids": [440, 440]},
        {"app_ids": [0]},
        {"app_ids": [-1]},
        {"app_ids": [1.5]},
        {"app_ids": ["440"]},
        {"app_ids": [True]},
        {"app_ids": [4_294_967_296]},
        {"app_ids": [1, 2, 3, 4, 5, 6]},
        {"app_ids": [440], "extra": "not allowed"},
    ],
)
def test_invalid_json_contract_returns_source_input_without_upstream_call(
    payload: dict[str, Any],
) -> None:
    fake = _FakeClient({})
    response = _client(fake).post(_PATH, json=payload)

    assert response.status_code == 400
    body = _assert_envelope(response)
    assert body["data"] is None
    assert body["warnings"] == []
    assert body["errors"] == [
        {
            "category": "source_input",
            "message": (
                "The Steam News request must contain 1 to 5 unique uint32 AppIDs."
            ),
            "field": "app_ids",
        }
    ]
    assert fake.calls == []


def test_malformed_json_and_query_parameters_fail_before_upstream() -> None:
    for response, fake in (
        (
            _client(_FakeClient({})).post(
                _PATH,
                content=b"not json",
                headers={"Content-Type": "application/json"},
            ),
            None,
        ),
        (
            _client(query_fake := _FakeClient({})).post(
                f"{_PATH}?count=1",
                json={"app_ids": [440]},
            ),
            query_fake,
        ),
    ):
        assert response.status_code == 400
        payload = _assert_envelope(response)
        assert payload["data"] is None
        assert payload["errors"][0]["category"] == "source_input"
        if fake is not None:
            assert fake.calls == []


def test_no_store_applies_to_framework_method_errors_on_the_source_path() -> None:
    fake = _FakeClient({})
    response = _client(fake).get(_PATH)

    assert response.status_code == 405
    assert response.headers["cache-control"] == "no-store"
    assert fake.calls == []


def test_backend_has_exactly_thirty_approved_method_path_operations() -> None:
    fake = _FakeClient({})
    app = _client(fake).app
    assert isinstance(app, FastAPI)
    operations: set[tuple[str, str]] = set()
    for route in app.routes:
        if isinstance(route, APIRoute):
            assert route.methods is not None
            operations.update((method, route.path) for method in route.methods)

    assert operations == {
        ("GET", "/api/health"),
        ("GET", "/api/examples"),
        ("POST", "/api/examples/{example_id}/run"),
        ("GET", "/api/research-report-examples"),
        ("POST", "/api/research-report-examples/{example_id}/run"),
        ("POST", "/api/research-reports/igdb-game-profile"),
        ("POST", "/api/research-reports/wikidata-game-profile"),
        ("POST", "/api/research-reports/igdb-wikidata-game-profile"),
        ("POST", "/api/research-reports/igdb-steam-store-profile"),
        ("POST", "/api/research-reports/igdb-steam-store-profile/user-page"),
        ("POST", "/api/research-reports/igdb-steam-store-player-feedback"),
        (
            "POST",
            "/api/research-reports/igdb-steam-store-player-feedback/user-page",
        ),
        ("GET", "/api/research-reports/history"),
        ("GET", "/api/research-reports/history/{report_id}"),
        ("DELETE", "/api/research-reports/history/{report_id}"),
        (
            "POST",
            "/api/research-reports/history/{report_id}/regeneration-intents",
        ),
        ("POST", "/api/research-reports/regeneration-intents/run"),
        (
            "POST",
            "/api/research-reports/regeneration-intents/igdb-steam-store-profile/user-page",
        ),
        (
            "POST",
            "/api/research-reports/regeneration-intents/igdb-steam-store-player-feedback/user-page",
        ),
        ("POST", "/api/custom/preview"),
        ("POST", "/api/custom/run"),
        ("POST", _PATH),
        ("POST", "/api/game-identities/resolve"),
        ("POST", "/api/game-identities/wikidata/resolve"),
        ("POST", "/api/game-identities/matches/resolve"),
        ("POST", "/api/projects"),
        ("GET", "/api/projects"),
        ("GET", "/api/projects/{project_id}"),
        ("DELETE", "/api/projects/{project_id}"),
        ("GET", "/api/projects/{project_id}/runs/{run_id}/decision-context"),
    }
