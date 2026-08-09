from __future__ import annotations

import json
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Literal

import httpx
import pytest

from game_market_intel.sources.steam_user_reviews import (
    STEAM_REVIEWS_MAX_RESPONSE_BYTES,
    HttpxSteamUserReviewsTransport,
    SteamReviewLanguage,
    SteamReviewPolarity,
    SteamUserReviewsCancelled,
    SteamUserReviewsError,
    SteamUserReviewsHttpResponse,
    SteamUserReviewsService,
    project_steam_user_review_response,
    steam_reviews_request_url,
)


class _AsyncBody(httpx.AsyncByteStream):
    def __init__(self, body: bytes) -> None:
        self._body = body

    async def __aiter__(self) -> AsyncIterator[bytes]:
        yield self._body


def _item(
    text: str,
    *,
    language: str = "english",
    voted_up: bool = True,
    created: int = 1_700_000_000,
) -> dict[str, object]:
    return {
        "language": language,
        "review": text,
        "timestamp_created": created,
        "timestamp_updated": created,
        "voted_up": voted_up,
        "steam_purchase": True,
        "received_for_free": False,
        "written_during_early_access": False,
        "author": {"steamid": "76561198000000000"},
        "recommendationid": "private-provider-id",
    }


def _response(items: list[dict[str, object]]) -> SteamUserReviewsHttpResponse:
    body = json.dumps(
        {
            "success": 1,
            "reviews": items,
            "query_summary": {"num_reviews": len(items)},
            "cursor": "unused",
        },
        ensure_ascii=False,
    ).encode("utf-8")
    return SteamUserReviewsHttpResponse(
        status_code=200,
        content_type="application/json; charset=utf-8",
        content_encoding="identity",
        content_length=str(len(body)),
        body=body,
    )


def _raw_response(
    body: bytes,
    *,
    status_code: int = 200,
    content_type: str | None = "application/json",
    content_encoding: str | None = "identity",
    content_length: str | None = None,
) -> SteamUserReviewsHttpResponse:
    return SteamUserReviewsHttpResponse(
        status_code=status_code,
        content_type=content_type,
        content_encoding=content_encoding,
        content_length=str(len(body)) if content_length is None else content_length,
        body=body,
    )


@pytest.mark.anyio
async def test_transport_constructs_the_exact_fixed_query_and_headers() -> None:
    observed: list[httpx.Request] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        observed.append(request)
        return httpx.Response(
            200,
            headers={"Content-Type": "application/json"},
            stream=_AsyncBody(b'{"success":1,"reviews":[]}'),
        )

    transport = HttpxSteamUserReviewsTransport(transport=httpx.MockTransport(handler))
    await transport.fetch_reviews(1145360, "english", "positive")

    assert len(observed) == 1
    request = observed[0]
    assert str(request.url) == (
        "https://store.steampowered.com/appreviews/1145360?json=1&filter=recent&"
        "language=english&cursor=%2A&review_type=positive&purchase_type=all&"
        "num_per_page=20"
    )
    assert request.headers["Accept"] == "application/json"
    assert request.headers["Accept-Encoding"] == "identity"
    assert request.headers["User-Agent"] == (
        "GameMarketIntelligenceAgent/0.1 "
        "(+https://github.com/Josh-Gamer/game-market-intelligence-agent)"
    )
    assert "day_range" not in request.url.params
    assert "filter_offtopic_activity" not in request.url.params
    assert "cookie" not in request.headers


def test_all_four_request_urls_are_exact_and_ordered() -> None:
    languages: tuple[SteamReviewLanguage, ...] = ("english", "schinese")
    polarities: tuple[SteamReviewPolarity, ...] = ("positive", "negative")
    assert [
        steam_reviews_request_url(1145360, language, polarity)
        for language in languages
        for polarity in polarities
    ] == [
        "https://store.steampowered.com/appreviews/1145360?json=1&filter=recent&language=english&cursor=%2A&review_type=positive&purchase_type=all&num_per_page=20",
        "https://store.steampowered.com/appreviews/1145360?json=1&filter=recent&language=english&cursor=%2A&review_type=negative&purchase_type=all&num_per_page=20",
        "https://store.steampowered.com/appreviews/1145360?json=1&filter=recent&language=schinese&cursor=%2A&review_type=positive&purchase_type=all&num_per_page=20",
        "https://store.steampowered.com/appreviews/1145360?json=1&filter=recent&language=schinese&cursor=%2A&review_type=negative&purchase_type=all&num_per_page=20",
    ]


@pytest.mark.parametrize(
    "response",
    [
        _raw_response(b'{"success":1,"reviews":[]}', status_code=302),
        _raw_response(b'{"success":1,"reviews":[]}', content_type=None),
        _raw_response(b'{"success":1,"reviews":[]}', content_type="text/json"),
        _raw_response(
            b'{"success":1,"reviews":[]}',
            content_type="application/json; charset=latin-1",
        ),
        _raw_response(b'{"success":1,"reviews":[]}', content_encoding="gzip"),
        _raw_response(b'{"success":1,"reviews":[]}', content_length="999"),
        _raw_response(b"\xff"),
        _raw_response(b'{"success":1,"success":1,"reviews":[]}'),
        _raw_response(b'{"success":1,"reviews":[],"unknown":NaN}'),
        _raw_response(b'{"success":true,"reviews":[]}'),
        _raw_response(b'{"success":1,"reviews":[],"cursor":1}'),
        _raw_response(
            b'{"success":1,"reviews":[],"query_summary":{"num_reviews":true}}'
        ),
    ],
)
def test_response_contract_fails_closed(response: SteamUserReviewsHttpResponse) -> None:
    with pytest.raises(SteamUserReviewsError):
        project_steam_user_review_response(
            response,
            steam_app_id=1145360,
            language="english",
            polarity="positive",
            retrieved_at=datetime(2026, 8, 9, tzinfo=UTC),
        )


def test_response_item_and_body_bounds_fail_closed() -> None:
    with pytest.raises(SteamUserReviewsError):
        project_steam_user_review_response(
            _response(
                [
                    _item(f"Meaningful bounded sample item {index} with detail.")
                    for index in range(21)
                ]
            ),
            steam_app_id=1145360,
            language="english",
            polarity="positive",
            retrieved_at=datetime(2026, 8, 9, tzinfo=UTC),
        )
    with pytest.raises(SteamUserReviewsError):
        project_steam_user_review_response(
            _raw_response(b" " * (STEAM_REVIEWS_MAX_RESPONSE_BYTES + 1)),
            steam_app_id=1145360,
            language="english",
            polarity="positive",
            retrieved_at=datetime(2026, 8, 9, tzinfo=UTC),
        )


def test_projection_uses_ordered_unique_eligible_items_and_count_only_metadata() -> (
    None
):
    items = [
        _item("Excellent combat flow with responsive controls and clear feedback."),
        _item("EXCELLENT  combat flow with responsive controls and clear feedback."),
        _item("too short"),
        _item("🙂🙂🙂🙂🙂🙂🙂🙂🙂🙂🙂🙂🙂🙂🙂🙂🙂🙂🙂🙂"),
        _item("Strong progression makes every new run feel meaningfully different."),
        _item("The visual style stays readable even during the busiest encounters."),
        _item("Cooperative play creates memorable tactical decisions with friends."),
        _item("A fifth eligible review remains outside the four-item projection cap."),
    ]
    projection = project_steam_user_review_response(
        _response(items),
        steam_app_id=1145360,
        language="english",
        polarity="positive",
        retrieved_at=datetime(2026, 8, 9, tzinfo=UTC),
    )

    assert projection.counts.received_count == 8
    assert projection.counts.eligible_count == 5
    assert projection.counts.projected_count == 4
    assert projection.counts.duplicate_omitted_count == 1
    assert projection.counts.short_omitted_count == 1
    assert projection.counts.unsafe_omitted_count == 1
    assert projection.counts.segment_bound_omitted_count == 1
    assert tuple(item.locator for item in projection.items) == (
        "reviews[english:positive:01]",
        "reviews[english:positive:02]",
        "reviews[english:positive:03]",
        "reviews[english:positive:04]",
    )
    assert "76561198000000000" not in projection.canonical_content_text()
    assert "private-provider-id" not in projection.canonical_content_text()


@pytest.mark.parametrize(
    "text,eligible",
    [
        ("战斗节奏清晰而且操作反馈稳定流畅表现优秀耐玩", True),
        ("𠀀𠀁𠀂𠀃𠀄𠀅体验12并且整体节奏稳定流畅优秀", True),
        ("豈更車賈滑串体验12并且整体节奏稳定流畅优秀", True),
        ("這個戰鬥系統節奏清晰而且反饋穩定整體表現優秀", True),
        ("ＡＢＣ full width tokens remain meaningful", True),
        ("！！！？？？……～～～～～～～～～～", False),
        ("好好好好好好好好好好好好好好好好好好好好", False),
    ],
)
def test_schinese_meaningful_predicate_is_unicode_deterministic(
    text: str,
    eligible: bool,
) -> None:
    projection = project_steam_user_review_response(
        _response([_item(text, language="schinese")]),
        steam_app_id=1145360,
        language="schinese",
        polarity="positive",
        retrieved_at=datetime(2026, 8, 9, tzinfo=UTC),
    )
    assert (projection.counts.projected_count == 1) is eligible


@pytest.mark.parametrize(
    "text,eligible",
    [
        ("战斗节奏清" + "12345678" + "！" * 20, False),
        ("战斗节奏清晰" + "1" + "！" * 20, False),
        ("战斗节奏清晰" + "12" + "！" * 20, True),
        ("mixed Chinese English review tokens are clear", True),
        ("https://example.com/only-a-review-link", False),
        ("🙂" * 20, False),
        ("\u0001three meaningful tokens remain", False),
    ],
)
def test_schinese_boundary_and_shared_safety_cases(text: str, eligible: bool) -> None:
    projection = project_steam_user_review_response(
        _response([_item(text, language="schinese")]),
        steam_app_id=1145360,
        language="schinese",
        polarity="positive",
        retrieved_at=datetime(2026, 8, 9, tzinfo=UTC),
    )
    assert (projection.counts.projected_count == 1) is eligible


def test_malformed_used_field_rejects_the_complete_response() -> None:
    item = _item("This otherwise valid review has a malformed used field value.")
    item["steam_purchase"] = 1
    with pytest.raises(SteamUserReviewsError):
        project_steam_user_review_response(
            _response([item]),
            steam_app_id=1145360,
            language="english",
            polarity="positive",
            retrieved_at=datetime(2026, 8, 9, tzinfo=UTC),
        )


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("language", "schinese"),
        ("review", 1),
        ("timestamp_created", True),
        ("timestamp_created", 0),
        ("timestamp_created", 10**30),
        ("timestamp_updated", 1_699_999_999),
        ("voted_up", 1),
        ("voted_up", False),
        ("received_for_free", 0),
        ("written_during_early_access", None),
    ],
)
def test_each_malformed_or_mismatched_used_field_rejects_the_response(
    field: str, value: object
) -> None:
    item = _item("This fake review has enough meaningful bounded words for validation.")
    item[field] = value
    with pytest.raises(SteamUserReviewsError):
        project_steam_user_review_response(
            _response([item]),
            steam_app_id=1145360,
            language="english",
            polarity="positive",
            retrieved_at=datetime(2026, 8, 9, tzinfo=UTC),
        )


def test_projection_counts_flags_timestamps_and_primary_omission_buckets() -> None:
    first = _item(
        "The first bounded fake sample has stable combat and clear controls.",
        created=1_700_000_000,
    )
    first["received_for_free"] = True
    second = _item(
        "A second bounded fake sample has readable encounters and useful pacing.",
        created=1_700_000_100,
    )
    second["written_during_early_access"] = True
    projection = project_steam_user_review_response(
        _response(
            [
                first,
                second,
                _item("short 🙂🙂🙂🙂"),
                _item("word " * 161),
            ]
        ),
        steam_app_id=1145360,
        language="english",
        polarity="positive",
        retrieved_at=datetime(2026, 8, 9, tzinfo=UTC),
    )
    counts = projection.counts
    assert counts.received_count == 4
    assert counts.eligible_count == counts.projected_count == 2
    assert counts.short_omitted_count == 1
    assert counts.overlong_omitted_count == 1
    assert counts.unsafe_omitted_count == counts.duplicate_omitted_count == 0
    assert counts.steam_purchase_projected_count == 2
    assert counts.received_for_free_projected_count == 1
    assert counts.early_access_projected_count == 1
    assert counts.oldest_projected_at == datetime.fromtimestamp(1_700_000_000, UTC)
    assert counts.newest_projected_at == datetime.fromtimestamp(1_700_000_100, UTC)


class _PairAtomicTransport:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []

    async def fetch_reviews(
        self,
        steam_app_id: int,
        language: Literal["english", "schinese"],
        polarity: Literal["positive", "negative"],
    ) -> SteamUserReviewsHttpResponse:
        del steam_app_id
        self.calls.append((language, polarity))
        if language == "english" and polarity == "negative":
            raise SteamUserReviewsError("safe failure")
        return _response(
            [
                _item(
                    (
                        "A bounded English review with enough meaningful words."
                        if language == "english"
                        else "战斗节奏清晰而且操作反馈稳定流畅"
                    ),
                    language=language,
                    voted_up=polarity == "positive",
                )
            ]
        )


@pytest.mark.anyio
async def test_pair_failure_discards_positive_and_continues_other_language() -> None:
    transport = _PairAtomicTransport()
    collection = await SteamUserReviewsService(transport).collect(1145360)

    assert transport.calls == [
        ("english", "positive"),
        ("english", "negative"),
        ("schinese", "positive"),
        ("schinese", "negative"),
    ]
    assert collection.language_pairs[0].status == "source_unavailable"
    assert collection.language_pairs[0].strata == ()
    assert collection.language_pairs[1].status == "collected"
    assert len(collection.collected_strata) == 2


@pytest.mark.anyio
async def test_positive_failure_short_circuits_only_its_language_pair() -> None:
    class _PositiveFailureTransport(_PairAtomicTransport):
        async def fetch_reviews(
            self,
            steam_app_id: int,
            language: Literal["english", "schinese"],
            polarity: Literal["positive", "negative"],
        ) -> SteamUserReviewsHttpResponse:
            if language == "english" and polarity == "positive":
                self.calls.append((language, polarity))
                raise SteamUserReviewsError("safe failure")
            return await super().fetch_reviews(steam_app_id, language, polarity)

    transport = _PositiveFailureTransport()
    collection = await SteamUserReviewsService(transport).collect(1145360)
    assert transport.calls == [
        ("english", "positive"),
        ("schinese", "positive"),
        ("schinese", "negative"),
    ]
    assert [pair.status for pair in collection.language_pairs] == [
        "source_unavailable",
        "collected",
    ]


@pytest.mark.anyio
async def test_cancellation_and_whole_stage_deadline_stop_without_publication() -> None:
    transport = _PairAtomicTransport()

    async def cancelled() -> bool:
        return True

    with pytest.raises(SteamUserReviewsCancelled):
        await SteamUserReviewsService(transport).collect(
            1145360, cancel_probe=cancelled
        )
    assert transport.calls == []

    times = iter((0.0, 40.0))
    with pytest.raises(SteamUserReviewsCancelled):
        await SteamUserReviewsService(
            transport,
            monotonic_clock=lambda: next(times),
        ).collect(1145360)
    assert transport.calls == []
