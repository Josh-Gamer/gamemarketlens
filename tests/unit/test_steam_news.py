from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator, Awaitable, Callable
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlsplit

import httpx
import pytest
from pytest import MonkeyPatch

from game_market_intel.sources import steam_news

_FETCHED_AT = "2026-07-26T18:00:00Z"

type _SteamNewsAction = (
    steam_news.SteamNewsHttpResponse
    | Exception
    | Callable[[], Awaitable[steam_news.SteamNewsHttpResponse]]
)


def _CLOCK() -> datetime:
    return datetime(2026, 7, 26, 18, 0, tzinfo=UTC)


def _item(app_id: int = 440, gid: str = "gid-1", **overrides: Any) -> dict[str, Any]:
    item: dict[str, Any] = {
        "gid": gid,
        "title": "  Patch notes  ",
        "url": "https://store.steampowered.com/news/app/440/view/1",
        "is_external_url": False,
        "author": "must be discarded",
        "contents": "  [b]Update[/b]\r\nLine two\rLine three  ",
        "feedlabel": "Community Announcements",
        "date": 1_700_000_000,
        "feedname": "steam_community_announcements",
        "feed_type": 1,
        "appid": app_id,
        "tags": ["patchnotes", "update"],
        "hidden": "must be discarded",
    }
    item.update(overrides)
    return item


def _body(
    app_id: int = 440,
    items: list[Any] | None = None,
    *,
    appnews_overrides: dict[str, Any] | None = None,
    top_overrides: dict[str, Any] | None = None,
) -> bytes:
    appnews: dict[str, Any] = {
        "appid": app_id,
        "newsitems": [_item(app_id)] if items is None else items,
        "count": 99,
    }
    appnews.update(appnews_overrides or {})
    payload: dict[str, Any] = {"appnews": appnews, "unexpected": "discard"}
    payload.update(top_overrides or {})
    return json.dumps(payload).encode("utf-8")


def _response(
    app_id: int = 440,
    items: list[Any] | None = None,
    *,
    status_code: int = 200,
    content_type: str | None = "application/json; charset=utf-8",
    content_length: str | None = None,
    body: bytes | None = None,
    appnews_overrides: dict[str, Any] | None = None,
) -> steam_news.SteamNewsHttpResponse:
    raw = (
        body
        if body is not None
        else _body(
            app_id,
            items,
            appnews_overrides=appnews_overrides,
        )
    )
    return steam_news.SteamNewsHttpResponse(
        status_code=status_code,
        content_type=content_type,
        content_length=content_length,
        body=raw,
    )


def _validated(
    response: steam_news.SteamNewsHttpResponse,
    *,
    app_id: int = 440,
) -> steam_news.SteamNewsAppResult:
    return steam_news.validate_steam_news_response(
        response,
        app_id=app_id,
        fetched_at_utc=_FETCHED_AT,
    )


class _FakeStream:
    def __init__(
        self,
        *,
        status_code: int = 200,
        headers: dict[str, str] | None = None,
        chunks: list[bytes] | None = None,
        enter_error: Exception | None = None,
    ) -> None:
        self.status_code = status_code
        self.headers = httpx.Headers(headers or {"Content-Type": "application/json"})
        self.chunks = chunks or []
        self.enter_error = enter_error
        self.iterated_chunks = 0

    async def __aenter__(self) -> _FakeStream:
        if self.enter_error:
            raise self.enter_error
        return self

    async def __aexit__(self, *_args: Any) -> None:
        return None

    async def aiter_bytes(self) -> AsyncIterator[bytes]:
        for chunk in self.chunks:
            self.iterated_chunks += 1
            yield chunk


class _FakeAsyncClient:
    def __init__(
        self,
        stream: _FakeStream,
        record: dict[str, Any],
        **kwargs: Any,
    ) -> None:
        self.fake_stream = stream
        self.record = record
        self.record["client_kwargs"] = kwargs

    async def __aenter__(self) -> _FakeAsyncClient:
        return self

    async def __aexit__(self, *_args: Any) -> None:
        return None

    def stream(self, method: str, url: str, **kwargs: Any) -> _FakeStream:
        self.record.setdefault("stream_calls", []).append((method, url, kwargs))
        return self.fake_stream


def test_http_client_uses_the_one_allowlisted_transport_contract(
    monkeypatch: MonkeyPatch,
) -> None:
    raw = _body()
    stream = _FakeStream(
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "Content-Length": str(len(raw)),
        },
        chunks=[raw[:17], raw[17:]],
    )
    record: dict[str, Any] = {}

    def factory(**kwargs: Any) -> _FakeAsyncClient:
        return _FakeAsyncClient(stream, record, **kwargs)

    monkeypatch.setattr(httpx, "AsyncClient", factory)
    response = asyncio.run(steam_news.HttpxSteamNewsClient().fetch_news(440))

    parsed = urlsplit(steam_news.STEAM_NEWS_URL)
    assert (parsed.scheme, parsed.hostname, parsed.path) == (
        "https",
        "api.steampowered.com",
        "/ISteamNews/GetNewsForApp/v2/",
    )
    assert response.body == raw
    assert stream.iterated_chunks == 2
    kwargs = record["client_kwargs"]
    assert kwargs["follow_redirects"] is False
    assert kwargs["trust_env"] is False
    assert kwargs["headers"] == {"Accept": "application/json"}
    assert isinstance(kwargs["timeout"], httpx.Timeout)
    assert kwargs["timeout"].connect == 5.0
    assert kwargs["timeout"].read == 5.0
    assert kwargs["timeout"].write == 5.0
    assert kwargs["timeout"].pool == 5.0
    assert set(kwargs) == {"follow_redirects", "trust_env", "timeout", "headers"}
    assert record["stream_calls"] == [
        (
            "GET",
            steam_news.STEAM_NEWS_URL,
            {
                "params": [
                    ("appid", "440"),
                    ("count", "5"),
                    ("maxlength", "1200"),
                ]
            },
        )
    ]


def test_http_client_rejects_declared_or_streamed_oversize_without_retry(
    monkeypatch: MonkeyPatch,
) -> None:
    for stream in (
        _FakeStream(
            headers={
                "Content-Type": "application/json",
                "Content-Length": "65537",
            },
            chunks=[b"not read"],
        ),
        _FakeStream(
            headers={"Content-Type": "application/json"},
            chunks=[b"x" * 65_536, b"y"],
        ),
    ):
        record: dict[str, Any] = {}

        def factory(**kwargs: Any) -> _FakeAsyncClient:
            return _FakeAsyncClient(stream, record, **kwargs)

        monkeypatch.setattr(httpx, "AsyncClient", factory)
        with pytest.raises(steam_news.SteamNewsResponseInvalidError):
            asyncio.run(steam_news.HttpxSteamNewsClient().fetch_news(440))
        assert len(record["stream_calls"]) == 1
    assert stream.iterated_chunks == 2


def test_http_client_maps_transport_failures_without_leaking_details(
    monkeypatch: MonkeyPatch,
) -> None:
    request = httpx.Request("GET", steam_news.STEAM_NEWS_URL)
    cases = (
        (
            httpx.ReadTimeout("private timeout detail", request=request),
            steam_news.SteamNewsTimeoutError,
        ),
        (
            httpx.ConnectError("private DNS detail", request=request),
            steam_news.SteamNewsUpstreamError,
        ),
    )
    for upstream_error, expected in cases:
        stream = _FakeStream(enter_error=upstream_error)
        record: dict[str, Any] = {}

        def factory(**kwargs: Any) -> _FakeAsyncClient:
            return _FakeAsyncClient(stream, record, **kwargs)

        monkeypatch.setattr(httpx, "AsyncClient", factory)
        with pytest.raises(expected) as captured:
            asyncio.run(steam_news.HttpxSteamNewsClient().fetch_news(440))
        assert str(captured.value) == ""
        assert len(record["stream_calls"]) == 1


def test_valid_response_maps_only_frozen_candidate_fields_and_normalizes_text() -> None:
    candidate = _validated(_response()).candidates[0]
    data = candidate.to_data()

    assert list(data) == [
        "candidate_id",
        "source_contract",
        "source_family",
        "collection_method",
        "app_id",
        "news_gid",
        "title",
        "source_url",
        "is_external_url",
        "feed_label",
        "feed_name",
        "published_at_unix",
        "published_at_utc",
        "fetched_at_utc",
        "source_excerpt",
        "tags",
    ]
    assert data["candidate_id"] == "steam-news-440-1"
    assert data["source_contract"] == "steam_news_candidate_v1"
    assert data["source_family"] == "official_steam_news"
    assert data["collection_method"] == "official_public_api"
    assert data["title"] == "Patch notes"
    assert data["source_excerpt"] == "[b]Update[/b]\nLine two\nLine three"
    assert data["published_at_utc"] == "2023-11-14T22:13:20Z"
    assert data["fetched_at_utc"] == _FETCHED_AT
    serialized = json.dumps(data)
    for forbidden in ("author", "feed_type", "hidden", "count"):
        assert forbidden not in serialized


def test_missing_tags_maps_to_empty_and_item_order_is_preserved() -> None:
    first = _item(gid="first")
    first.pop("tags")
    second = _item(gid="second", title="Second")
    result = _validated(_response(items=[first, second]))

    assert [candidate.news_gid for candidate in result.candidates] == [
        "first",
        "second",
    ]
    assert result.candidates[0].tags == ()
    assert result.candidates[1].tags == ("patchnotes", "update")


def test_excerpt_at_projection_cap_is_unchanged_without_truncation() -> None:
    contents = "x" * 1_200
    result = _validated(_response(items=[_item(contents=contents)]))

    assert result.candidates[0].source_excerpt == contents
    assert result.truncated_excerpt_count == 0


@pytest.mark.parametrize("scalar_count", [1_203, 2_048])
def test_safe_receive_text_is_projected_to_the_public_cap(scalar_count: int) -> None:
    contents = "x" * scalar_count
    result = _validated(_response(items=[_item(contents=contents)]))

    assert result.candidates[0].source_excerpt == "x" * 1_200
    assert result.truncated_excerpt_count == 1


@pytest.mark.parametrize(
    "contents",
    [
        "x" * 2_049,
        "\U0001f600" * 2_048 + "x",
    ],
)
def test_excerpt_above_either_receive_ceiling_fails_closed(contents: str) -> None:
    with pytest.raises(steam_news.SteamNewsResponseInvalidError):
        _validated(_response(items=[_item(contents=contents)]))


def test_exact_receive_byte_ceiling_is_accepted_and_projected_safely() -> None:
    contents = "\U0001f600" * 2_048
    result = _validated(_response(items=[_item(contents=contents)]))
    projected = result.candidates[0].source_excerpt

    assert len(contents) == 2_048
    assert len(contents.encode("utf-8")) == 8_192
    assert projected == "\U0001f600" * 1_200
    assert len(projected) == 1_200
    assert len(projected.encode("utf-8")) == 4_800
    assert not projected.endswith("…")
    assert result.truncated_excerpt_count == 1


@pytest.mark.parametrize("unsafe", ["\x00", "\ud800", "\x01"])
def test_unsafe_content_after_projection_boundary_still_fails_closed(
    unsafe: str,
) -> None:
    with pytest.raises(steam_news.SteamNewsResponseInvalidError):
        _validated(_response(items=[_item(contents="x" * 1_200 + unsafe)]))


def test_foreign_items_are_omitted_before_other_fields_are_read() -> None:
    result = _validated(
        _response(
            items=[
                {"appid": 570, "title": 7, "contents": "foreign secret"},
                _item(gid="matching"),
            ]
        )
    )

    assert [candidate.candidate_id for candidate in result.candidates] == [
        "steam-news-440-2"
    ]
    assert result.mismatched_item_count == 1
    assert result.truncated_excerpt_count == 0
    assert "foreign secret" not in json.dumps(result.to_data())


def test_multiple_foreign_items_preserve_matching_response_ordinals() -> None:
    result = _validated(
        _response(
            items=[
                {"appid": 570},
                _item(gid="matching-2"),
                {"appid": 730},
                _item(gid="matching-4"),
                _item(gid="matching-5"),
            ]
        )
    )

    assert [candidate.candidate_id for candidate in result.candidates] == [
        "steam-news-440-2",
        "steam-news-440-4",
        "steam-news-440-5",
    ]
    assert result.mismatched_item_count == 2


def test_all_foreign_items_fail_closed_instead_of_becoming_empty() -> None:
    with pytest.raises(steam_news.SteamNewsResponseInvalidError):
        _validated(_response(items=[{"appid": 570}, {"appid": 730}]))


@pytest.mark.parametrize(
    "item",
    [
        {},
        {"appid": True},
        {"appid": "570"},
        {"appid": -1},
        {"appid": 4_294_967_296},
    ],
)
def test_missing_or_invalid_item_appid_still_fails_closed(item: dict[str, Any]) -> None:
    with pytest.raises(steam_news.SteamNewsResponseInvalidError):
        _validated(_response(items=[item]))


def test_duplicate_gid_scope_uses_only_matching_candidates() -> None:
    result = _validated(
        _response(
            items=[
                {"appid": 570, "gid": "duplicate"},
                _item(gid="duplicate"),
                _item(gid="matching-unique"),
            ]
        )
    )

    assert [candidate.news_gid for candidate in result.candidates] == [
        "duplicate",
        "matching-unique",
    ]
    with pytest.raises(steam_news.SteamNewsResponseInvalidError):
        _validated(_response(items=[_item(gid="duplicate"), _item(gid="duplicate")]))


@pytest.mark.parametrize(
    ("response", "app_id"),
    [
        (_response(content_type="text/html"), 440),
        (_response(content_type=None), 440),
        (_response(content_length="65537"), 440),
        (_response(content_length="invalid"), 440),
        (_response(body=b"x" * 65_537), 440),
        (_response(body=b"\xff"), 440),
        (_response(body=b"{"), 440),
        (_response(body=b"[]"), 440),
        (_response(body=b'{"missing":{}}'), 440),
        (_response(body=b'{"appnews":[]}'), 440),
        (_response(appnews_overrides={"appid": 570}), 440),
        (_response(appnews_overrides={"newsitems": "wrong"}), 440),
        (_response(items=[_item(gid=str(index)) for index in range(6)]), 440),
        (_response(items=[_item(), _item()]), 440),
    ],
)
def test_invalid_envelopes_and_atomic_group_rules_fail_closed(
    response: steam_news.SteamNewsHttpResponse,
    app_id: int,
) -> None:
    with pytest.raises(steam_news.SteamNewsResponseInvalidError):
        _validated(response, app_id=app_id)


@pytest.mark.parametrize(
    ("mutator", "label"),
    [
        (lambda item: item.pop("title"), "missing required field"),
        (lambda item: item.update(title=7), "wrong title type"),
        (lambda item: item.update(is_external_url=1), "wrong bool type"),
        (lambda item: item.update(appid=True), "bool AppID"),
        (lambda item: item.update(date=True), "bool timestamp"),
        (lambda item: item.update(date=-1), "timestamp below bound"),
        (lambda item: item.update(date=4_102_444_801), "timestamp above bound"),
        (lambda item: item.update(tags="wrong"), "wrong tags type"),
        (lambda item: item.update(tags=["tag"] * 17), "too many tags"),
        (lambda item: item.update(tags=["x" * 65]), "oversized tag"),
        (lambda item: item.update(tags=["x" * 64] * 9), "combined tag cap"),
        (lambda item: item.update(title="x" * 301), "title cap"),
        (lambda item: item.update(gid="x" * 129), "GID cap"),
        (lambda item: item.update(feedlabel="x" * 129), "feed label cap"),
        (lambda item: item.update(feedname="x" * 129), "feed name cap"),
        (lambda item: item.update(url="https://example.com/" + "x" * 2_050), "URL cap"),
        (lambda item: item.update(title="bad\x00value"), "NUL"),
        (lambda item: item.update(title="bad\tvalue"), "single-line control"),
        (lambda item: item.update(contents="bad\x01value"), "excerpt control"),
        (lambda item: item.update(title="bad\ud800value"), "surrogate"),
    ],
)
def test_invalid_item_fields_fail_the_whole_app_group(
    mutator: Any,
    label: str,
) -> None:
    item = _item()
    mutator(item)
    with pytest.raises(steam_news.SteamNewsResponseInvalidError):
        _validated(_response(items=[_item(gid="usable"), item]))
    assert label


@pytest.mark.parametrize(
    "url",
    [
        "/relative",
        "ftp://example.com/news",
        "https:///missing-host",
        "https://user@example.com/news",
        "https://user:password@example.com/news",
        "https://example.com:444/news",
        "https://example.com/news\nnext",
    ],
)
def test_source_url_policy_rejects_unapproved_shapes(url: str) -> None:
    with pytest.raises(steam_news.SteamNewsResponseInvalidError):
        _validated(_response(items=[_item(url=url)]))


def test_source_url_policy_accepts_http_https_and_allowed_ports() -> None:
    urls = [
        "http://example.com/news",
        "http://example.com:80/news",
        "https://example.com/news",
        "https://example.com:443/news",
    ]
    for url in urls:
        result = _validated(_response(items=[_item(url=f"  {url}  ")]))
        assert result.candidates[0].source_url == url


class _StaticClient:
    def __init__(self, actions: dict[int, _SteamNewsAction]) -> None:
        self.actions = actions
        self.calls: list[int] = []

    async def fetch_news(self, app_id: int) -> steam_news.SteamNewsHttpResponse:
        self.calls.append(app_id)
        action = self.actions[app_id]
        if isinstance(action, Exception):
            raise action
        if callable(action):
            return await action()
        return action


def test_operation_keeps_exact_projection_cap_without_warning() -> None:
    client = _StaticClient({440: _response(440, [_item(440, contents="x" * 1_200)])})
    result = asyncio.run(
        steam_news.fetch_steam_news_candidates(client, [440], clock=_CLOCK)
    )

    assert result.status_code == 200
    assert result.warnings == ()
    assert result.data is not None
    assert result.data["app_results"][0]["candidates"][0]["source_excerpt"] == (
        "x" * 1_200
    )


def test_operation_reports_one_aggregate_count_only_partial_warning() -> None:
    client = _StaticClient(
        {
            440: _response(
                440,
                [
                    {"appid": 570, "title": "foreign title", "url": "foreign url"},
                    _item(440, "matching-2", contents="x" * 1_203),
                    {"appid": 730, "contents": "foreign excerpt", "gid": "foreign"},
                    _item(440, "matching-4"),
                ],
            )
        }
    )
    result = asyncio.run(
        steam_news.fetch_steam_news_candidates(client, [440], clock=_CLOCK)
    )

    assert result.status_code == 200
    assert result.data is not None
    assert [
        candidate["candidate_id"]
        for candidate in result.data["app_results"][0]["candidates"]
    ] == ["steam-news-440-2", "steam-news-440-4"]
    assert len(result.warnings) == 1
    warning = result.warnings[0]
    assert warning.category == "source_partial"
    assert warning.message == (
        "Steam News returned a partial validated result for AppID 440: "
        "2 items were excluded because they belonged to another AppID; "
        "1 excerpt was shortened to the display-safe limit."
    )
    serialized = json.dumps(warning.__dict__)
    for forbidden in (
        "570",
        "730",
        "foreign title",
        "foreign url",
        "foreign excerpt",
        "foreign",
        "matching-2",
        "steam-news-440-2",
    ):
        assert forbidden not in serialized


def test_operation_maps_all_mismatched_items_to_invalid_response() -> None:
    client = _StaticClient({440: _response(440, [{"appid": 570}, {"appid": 730}])})
    result = asyncio.run(
        steam_news.fetch_steam_news_candidates(client, [440], clock=_CLOCK)
    )

    assert result.status_code == 502
    assert result.data is None
    assert result.warnings == ()
    assert [error.category for error in result.errors] == ["source_response_invalid"]


def test_mixed_success_partial_and_failure_order_remains_stable() -> None:
    client = _StaticClient(
        {
            440: _response(440, [{"appid": 570}, _item(440, "partial")]),
            570: _response(570, [{"appid": 730}]),
            730: _response(730, [_item(730, "success")]),
        }
    )
    result = asyncio.run(
        steam_news.fetch_steam_news_candidates(client, [440, 570, 730], clock=_CLOCK)
    )

    assert result.status_code == 200
    assert result.data is not None
    assert [group["app_id"] for group in result.data["app_results"]] == [440, 730]
    assert result.data["app_results"][0]["candidates"][0]["candidate_id"] == (
        "steam-news-440-2"
    )
    assert [warning.category for warning in result.warnings] == ["source_partial"]
    assert [(error.category, error.field) for error in result.errors] == [
        ("source_response_invalid", "app_ids[1]")
    ]


def test_operation_preserves_request_and_item_order_with_partial_success() -> None:
    client = _StaticClient(
        {
            440: _response(440, [_item(440, "a"), _item(440, "b")]),
            570: _response(570, status_code=429),
            730: _response(730, [_item(730, "c")]),
        }
    )
    result = asyncio.run(
        steam_news.fetch_steam_news_candidates(client, [440, 570, 730], clock=_CLOCK)
    )

    assert result.status_code == 200
    assert result.data is not None
    assert result.data["requested_app_ids"] == [440, 570, 730]
    assert [group["app_id"] for group in result.data["app_results"]] == [440, 730]
    assert [
        candidate["news_gid"]
        for candidate in result.data["app_results"][0]["candidates"]
    ] == ["a", "b"]
    assert result.data["total_candidate_count"] == 3
    assert [(error.category, error.field) for error in result.errors] == [
        ("source_rate_limited", "app_ids[1]")
    ]
    assert sorted(client.calls) == [440, 570, 730]


def test_valid_empty_group_is_success_with_source_empty_warning() -> None:
    client = _StaticClient({440: _response(440, [])})
    result = asyncio.run(
        steam_news.fetch_steam_news_candidates(client, [440], clock=_CLOCK)
    )

    assert result.status_code == 200
    assert result.data is not None
    assert result.data["app_results"] == [
        {
            "app_id": 440,
            "candidate_count": 0,
            "candidates": [],
        }
    ]
    assert result.data["total_candidate_count"] == 0
    assert [warning.category for warning in result.warnings] == ["source_empty"]
    assert result.errors == ()


@pytest.mark.parametrize(
    ("actions", "expected_status", "expected_categories"),
    [
        ({440: _response(440, status_code=429)}, 429, ["source_rate_limited"]),
        ({440: steam_news.SteamNewsTimeoutError()}, 504, ["source_timeout"]),
        ({440: _response(440, status_code=302)}, 502, ["source_upstream"]),
        ({440: _response(440, status_code=403)}, 502, ["source_upstream"]),
        ({440: _response(440, status_code=404)}, 502, ["source_upstream"]),
        ({440: _response(440, status_code=500)}, 502, ["source_upstream"]),
        ({440: steam_news.SteamNewsUpstreamError()}, 502, ["source_upstream"]),
        (
            {440: _response(440, body=b"private raw body")},
            502,
            ["source_response_invalid"],
        ),
        (
            {
                440: _response(440, status_code=429),
                570: steam_news.SteamNewsTimeoutError(),
            },
            502,
            ["source_rate_limited", "source_timeout"],
        ),
    ],
)
def test_all_failed_status_and_safe_error_mapping(
    actions: dict[int, _SteamNewsAction],
    expected_status: int,
    expected_categories: list[str],
) -> None:
    client = _StaticClient(actions)
    result = asyncio.run(
        steam_news.fetch_steam_news_candidates(
            client,
            list(actions),
            clock=_CLOCK,
        )
    )

    assert result.status_code == expected_status
    assert result.data is None
    assert [error.category for error in result.errors] == expected_categories
    serialized = json.dumps([error.__dict__ for error in result.errors]).lower()
    for forbidden in (
        "private raw body",
        "traceback",
        "httpx",
        "c:\\users",
        "token",
        "secret",
    ):
        assert forbidden not in serialized


def test_maximum_concurrency_is_two() -> None:
    class ConcurrentClient:
        def __init__(self) -> None:
            self.active = 0
            self.maximum = 0

        async def fetch_news(self, app_id: int) -> steam_news.SteamNewsHttpResponse:
            self.active += 1
            self.maximum = max(self.maximum, self.active)
            await asyncio.sleep(0.01)
            self.active -= 1
            return _response(app_id)

    client = ConcurrentClient()
    result = asyncio.run(
        steam_news.fetch_steam_news_candidates(
            client,
            [440, 570, 730, 10, 20],
            clock=_CLOCK,
        )
    )

    assert result.status_code == 200
    assert client.maximum == 2


def test_per_app_and_overall_timeouts_are_explicit_and_cancel_work(
    monkeypatch: MonkeyPatch,
) -> None:
    for per_app_timeout, overall_timeout in ((0.01, 0.1), (0.1, 0.01)):
        cancelled = 0

        class NeverClient:
            async def fetch_news(
                self, _app_id: int
            ) -> steam_news.SteamNewsHttpResponse:
                nonlocal cancelled
                try:
                    await asyncio.Event().wait()
                except asyncio.CancelledError:
                    cancelled += 1
                    raise
                raise AssertionError("unreachable")

        monkeypatch.setattr(steam_news, "PER_APP_TIMEOUT_SECONDS", per_app_timeout)
        monkeypatch.setattr(steam_news, "OVERALL_TIMEOUT_SECONDS", overall_timeout)
        result = asyncio.run(
            steam_news.fetch_steam_news_candidates(
                NeverClient(),
                [440, 570],
                clock=_CLOCK,
            )
        )

        assert result.status_code == 504
        assert [error.category for error in result.errors] == [
            "source_timeout",
            "source_timeout",
        ]
        assert cancelled == 2


def test_caller_cancellation_propagates_and_cancels_upstream() -> None:
    started = asyncio.Event()
    cancelled = asyncio.Event()

    class NeverClient:
        async def fetch_news(self, _app_id: int) -> steam_news.SteamNewsHttpResponse:
            started.set()
            try:
                await asyncio.Event().wait()
            except asyncio.CancelledError:
                cancelled.set()
                raise
            raise AssertionError("unreachable")

    async def scenario() -> None:
        task = asyncio.create_task(
            steam_news.fetch_steam_news_candidates(NeverClient(), [440], clock=_CLOCK)
        )
        await started.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert cancelled.is_set()

    asyncio.run(scenario())
