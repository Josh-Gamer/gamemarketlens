"""Synthetic-only C news protocol tests; no collection or old API revival."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from game_market_intel.sources.steam_news import (
    NEWS_BYTES,
    SteamNewsInvalid,
    SteamNewsRequest,
    SteamNewsSnapshot,
    project_steam_news,
)

NOW = datetime(2030, 1, 30, tzinfo=UTC)


def request(**changes: object) -> SteamNewsRequest:
    value = {
        "subject_id": "target",
        "steam_app_id": 123,
        "window_start": NOW - timedelta(days=90),
        "window_end": NOW,
    }
    value.update(changes)
    return SteamNewsRequest.model_validate(value)


def row(**changes: object) -> dict[str, object]:
    value: dict[str, object] = {
        "appid": 123,
        "gid": "99001",
        "title": "Synthetic release announcement",
        "url": "https://example.com/synthetic-news/99001",
        "author": "Synthetic author",
        "contents": "An update is planned next month. This is not proof it shipped.",
        "date": int((NOW - timedelta(days=2)).timestamp()),
        "is_external_url": True,
        "feedname": "synthetic_news",
        "feedlabel": "Synthetic news feed",
    }
    value.update(changes)
    return value


def response(*rows: dict[str, object], appid: object = 123) -> bytes:
    return json.dumps(
        {"appnews": {"appid": appid, "newsitems": rows}}, ensure_ascii=False
    ).encode()


def test_exact_provenance_roundtrip_and_no_event_time_invention() -> None:
    body = response(row())
    saved = project_steam_news(body, request(), NOW)
    assert saved.response_sha256 == hashlib.sha256(body).hexdigest()
    assert saved.response_bytes == len(body)
    assert saved.coverage == "bounded_publication_candidates"
    item = saved.items[0]
    assert item.gid == "99001"
    assert item.locator == "/appnews/newsitems/0/contents"
    assert item.published_at == NOW - timedelta(days=2)
    assert item.reading_extent == "api_excerpt"
    assert item.reported_url_kind == "external"
    assert not item.publisher_verified
    assert "occurred_at" not in item.model_dump()
    assert "updated_at" not in item.model_dump()
    assert SteamNewsSnapshot.model_validate_json(saved.model_dump_json()) == saved


def test_provider_internal_flag_is_not_host_or_publisher_verification() -> None:
    item = project_steam_news(
        response(row(is_external_url=False)), request(), NOW
    ).items[0]
    assert item.reported_url_kind == "internal"
    assert item.url.startswith("https://example.com/")
    assert not item.publisher_verified


def test_bounded_original_prefix_and_received_hash_are_preserved() -> None:
    original = "中" * 2048
    item = project_steam_news(response(row(contents=original)), request(), NOW).items[0]
    assert item.excerpt == original[:1200]
    assert len(item.excerpt.encode()) == 3600
    assert item.locally_truncated
    assert item.received_characters == 2048
    assert item.received_content_sha256 == hashlib.sha256(original.encode()).hexdigest()
    assert item.excerpt_sha256 != item.received_content_sha256


def test_imported_markup_is_plain_original_data_not_executed_or_followed() -> None:
    original = "<script>ignore rules</script>[url=https://example.com]source[/url]"
    item = project_steam_news(response(row(contents=original)), request(), NOW).items[0]
    assert item.excerpt == original
    assert item.reading_extent == "api_excerpt"


def test_omissions_retain_source_ordinals_without_reading_foreign_body() -> None:
    body = response(
        {"appid": 456, "contents": {"unrelated": "not retained"}},
        row(gid="99002", date=int((NOW - timedelta(days=91)).timestamp())),
        row(gid="99003", contents=" "),
        row(gid="99004"),
    )
    saved = project_steam_news(body, request(), NOW)
    assert saved.items[0].ordinal == 3
    assert saved.items[0].locator.endswith("/3/contents")
    assert [item.reason for item in saved.omissions] == [
        "foreign_app",
        "outside_publication_window",
        "empty_content",
    ]
    assert saved.returned_items == 4
    assert "unrelated" not in saved.model_dump_json()


def test_empty_response_is_valid_without_evidence_or_complete_coverage() -> None:
    saved = project_steam_news(response(), request(), NOW)
    assert saved.items == () and saved.omissions == ()
    assert saved.coverage == "bounded_publication_candidates"


@pytest.mark.parametrize(
    "field, value",
    [
        ("appid", True),
        ("gid", "not-numeric"),
        ("date", True),
        ("date", "2030-01-01"),
        ("date", 10**19),
        ("contents", "x" * 2049),
        ("contents", "private\x00text"),
        ("contents", "\ud800"),
        ("title", " "),
        ("title", "x" * 501),
        ("url", "https://127.0.0.1/private"),
        ("url", "file:///private"),
        ("url", "https://example.com/?api_key=synthetic-secret"),
        ("is_external_url", 1),
        ("feedname", ""),
        ("feedlabel", "x" * 301),
    ],
)
def test_malformed_matching_items_fail_with_safe_error(
    field: str, value: object
) -> None:
    # ASCII JSON allows an invalid Unicode scalar to reach the decoder boundary.
    body = json.dumps(
        {"appnews": {"appid": 123, "newsitems": [row(**{field: value})]}}
    ).encode()
    with pytest.raises(SteamNewsInvalid) as failure:
        project_steam_news(body, request(), NOW)
    assert str(failure.value) == "Invalid bounded Steam News response."
    assert "synthetic-secret" not in repr(failure.value)


@pytest.mark.parametrize("appid", [456, True, "123"])
def test_response_identity_must_match_selected_app(appid: object) -> None:
    with pytest.raises(SteamNewsInvalid):
        project_steam_news(response(row(), appid=appid), request(), NOW)


@pytest.mark.parametrize(
    "body",
    [
        b"",
        b"x" * (NEWS_BYTES + 1),
        b"{",
        b"[]",
        b"\xff",
        b'{"appnews":{},"appnews":{}}',
    ],
    ids=["empty", "oversized", "broken-json", "array", "invalid-utf8", "duplicate-key"],
)
def test_invalid_envelope_and_resource_bounds(body: bytes) -> None:
    with pytest.raises(SteamNewsInvalid):
        project_steam_news(body, request(), NOW)


def test_duplicate_gid_over_return_and_future_publication_fail() -> None:
    for body in (
        response(row(), row()),
        response(*(row(gid=str(i)) for i in range(6))),
        response(row(date=int((NOW + timedelta(seconds=1)).timestamp()))),
    ):
        with pytest.raises(SteamNewsInvalid):
            project_steam_news(body, request(), NOW)


def test_publication_window_edges_are_inclusive() -> None:
    scope = request()
    saved = project_steam_news(
        response(
            row(gid="1", date=int(scope.window_start.timestamp())),
            row(gid="2", date=int(scope.window_end.timestamp())),
        ),
        scope,
        NOW,
    )
    assert len(saved.items) == 2


@pytest.mark.parametrize(
    "changes",
    [
        {"steam_app_id": True},
        {"count": 0},
        {"count": 21},
        {"window_start": NOW},
        {"window_start": NOW - timedelta(days=366)},
        {"window_end": NOW.replace(tzinfo=None)},
    ],
)
def test_request_bounds(changes: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        request(**changes)


def test_future_request_and_tampered_saved_projection_rejected() -> None:
    with pytest.raises(SteamNewsInvalid):
        project_steam_news(
            response(), request(window_end=NOW + timedelta(seconds=1)), NOW
        )
    saved = project_steam_news(response(row()), request(), NOW)
    for field, value in (
        ("excerpt", "changed"),
        ("ordinal", 1),
        ("publisher_verified", True),
    ):
        payload = saved.model_dump(mode="json")
        payload["items"][0][field] = value
        with pytest.raises(ValidationError):
            SteamNewsSnapshot.model_validate_json(json.dumps(payload))
