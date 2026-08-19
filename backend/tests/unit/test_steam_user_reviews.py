from __future__ import annotations

import json
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Literal

import httpx
import pytest

import game_market_intel.sources.steam_user_reviews as reviews_module
from game_market_intel.sources.steam_user_reviews import (
    STEAM_REVIEWS_MAX_RESPONSE_BYTES,
    HttpxSteamUserReviewsTransport,
    SteamReviewLanguage,
    SteamReviewPolarity,
    SteamUserReviewExpectedFailure,
    SteamUserReviewExpectedFailureCategory,
    SteamUserReviewPairFailure,
    SteamUserReviewPairResult,
    SteamUserReviewsCancelled,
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


def _expected_failure(
    category: SteamUserReviewExpectedFailureCategory,
) -> SteamUserReviewExpectedFailure:
    if category == "response_contract":
        return SteamUserReviewExpectedFailure.for_response_contract("json_syntax")
    return SteamUserReviewExpectedFailure(category)


def _pair_failure(
    language: SteamReviewLanguage,
    polarity: SteamReviewPolarity,
    category: SteamUserReviewExpectedFailureCategory,
) -> SteamUserReviewPairFailure:
    if category == "response_contract":
        return SteamUserReviewPairFailure.for_response_contract(
            language, polarity, "json_syntax"
        )
    return SteamUserReviewPairFailure(language, polarity, category)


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
        _raw_response(b'{"success":1,"reviews":[]}', content_type=None),
        _raw_response(b'{"success":1,"reviews":[]}', content_type="text/json"),
        _raw_response(
            b'{"success":1,"reviews":[]}',
            content_type="application/json; charset=latin-1",
        ),
        _raw_response(b'{"success":1,"reviews":[]}', content_encoding="gzip"),
        _raw_response(b'{"success":1,"reviews":[]}', content_length="999"),
        _raw_response(b'{"success":1,"reviews":[]}', content_length="invalid"),
        _raw_response(
            b'{"success":1,"reviews":[]}',
            content_length=str(STEAM_REVIEWS_MAX_RESPONSE_BYTES + 1),
        ),
        _raw_response(b"\xff"),
        _raw_response(b'{"success":1,"reviews":['),
        _raw_response(b'{"success":1,"success":1,"reviews":[]}'),
        _raw_response(b'{"success":1,"reviews":[],"unknown":NaN}'),
        _raw_response(b'{"success":true,"reviews":[]}'),
        _raw_response(b'{"success":0,"reviews":[]}'),
        _raw_response(b'{"success":1}'),
        _raw_response(b'{"success":1,"reviews":{}}'),
        _raw_response(b'{"success":1,"reviews":[],"cursor":1}'),
        _raw_response(b'{"success":1,"reviews":[],"query_summary":[]}'),
        _raw_response(
            b'{"success":1,"reviews":[],"query_summary":{"num_reviews":true}}'
        ),
    ],
)
def test_response_contract_fails_closed(response: SteamUserReviewsHttpResponse) -> None:
    with pytest.raises(SteamUserReviewExpectedFailure) as exc_info:
        project_steam_user_review_response(
            response,
            steam_app_id=1145360,
            language="english",
            polarity="positive",
            retrieved_at=datetime(2026, 8, 9, tzinfo=UTC),
        )
    assert exc_info.value.category == "response_contract"


def test_response_item_and_body_bounds_fail_closed() -> None:
    with pytest.raises(SteamUserReviewExpectedFailure) as received_exc:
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
    assert received_exc.value.category == "response_contract"
    with pytest.raises(SteamUserReviewExpectedFailure) as body_exc:
        project_steam_user_review_response(
            _raw_response(b" " * (STEAM_REVIEWS_MAX_RESPONSE_BYTES + 1)),
            steam_app_id=1145360,
            language="english",
            polarity="positive",
            retrieved_at=datetime(2026, 8, 9, tzinfo=UTC),
        )
    assert body_exc.value.category == "response_contract"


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
    with pytest.raises(SteamUserReviewExpectedFailure) as exc_info:
        project_steam_user_review_response(
            _response([item]),
            steam_app_id=1145360,
            language="english",
            polarity="positive",
            retrieved_at=datetime(2026, 8, 9, tzinfo=UTC),
        )
    assert exc_info.value.category == "response_contract"


def test_missing_used_field_and_receive_bounds_are_response_contracts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    missing = _item("A bounded synthetic item has sufficient meaningful content.")
    del missing["steam_purchase"]
    with pytest.raises(SteamUserReviewExpectedFailure) as missing_exc:
        project_steam_user_review_response(
            _response([missing]),
            steam_app_id=1145360,
            language="english",
            polarity="positive",
            retrieved_at=datetime(2026, 8, 9, tzinfo=UTC),
        )
    assert missing_exc.value.category == "response_contract"

    scalar_item = _item("a" * 8_001)
    with pytest.raises(SteamUserReviewExpectedFailure) as scalar_exc:
        project_steam_user_review_response(
            _response([scalar_item]),
            steam_app_id=1145360,
            language="english",
            polarity="positive",
            retrieved_at=datetime(2026, 8, 9, tzinfo=UTC),
        )
    assert scalar_exc.value.category == "response_contract"

    monkeypatch.setattr(reviews_module, "STEAM_REVIEW_RECEIVE_BYTES", 10)
    byte_item = _item("A bounded synthetic item has sufficient meaningful content.")
    with pytest.raises(SteamUserReviewExpectedFailure) as byte_exc:
        project_steam_user_review_response(
            _response([byte_item]),
            steam_app_id=1145360,
            language="english",
            polarity="positive",
            retrieved_at=datetime(2026, 8, 9, tzinfo=UTC),
        )
    assert byte_exc.value.category == "response_contract"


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
    with pytest.raises(SteamUserReviewExpectedFailure) as exc_info:
        project_steam_user_review_response(
            _response([item]),
            steam_app_id=1145360,
            language="english",
            polarity="positive",
            retrieved_at=datetime(2026, 8, 9, tzinfo=UTC),
        )
    assert exc_info.value.category == "response_contract"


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
            raise SteamUserReviewExpectedFailure("request_timeout")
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
                raise SteamUserReviewExpectedFailure("request_timeout")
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
    assert collection.language_pairs[0].failure == SteamUserReviewPairFailure(
        "english", "positive", "request_timeout"
    )


@pytest.mark.anyio
@pytest.mark.parametrize(
    "category",
    [
        "request_timeout",
        "request_transport",
        "upstream_status",
        "response_contract",
        "projection_contract",
    ],
)
@pytest.mark.parametrize(
    ("language", "polarity"),
    [
        ("english", "positive"),
        ("english", "negative"),
        ("schinese", "positive"),
        ("schinese", "negative"),
    ],
)
async def test_each_expected_failure_keeps_only_typed_pair_safe_authority(
    category: SteamUserReviewExpectedFailureCategory,
    language: SteamReviewLanguage,
    polarity: SteamReviewPolarity,
) -> None:
    class _FailureTransport:
        def __init__(self) -> None:
            self.calls: list[tuple[SteamReviewLanguage, SteamReviewPolarity]] = []

        async def fetch_reviews(
            self,
            steam_app_id: int,
            requested_language: SteamReviewLanguage,
            requested_polarity: SteamReviewPolarity,
        ) -> SteamUserReviewsHttpResponse:
            assert steam_app_id == 1145360
            self.calls.append((requested_language, requested_polarity))
            if (requested_language, requested_polarity) == (language, polarity):
                raise _expected_failure(category)
            return _response([])

    transport = _FailureTransport()
    collection = await SteamUserReviewsService(transport).collect(1145360)
    pair = next(
        item for item in collection.language_pairs if item.language_code == language
    )
    assert pair.status == "source_unavailable"
    assert pair.strata == ()
    assert pair.failure == _pair_failure(language, polarity, category)
    assert set(pair.failure.__dict__) == {
        "language_code",
        "failed_polarity",
        "category",
        "response_contract_diagnostic",
    }
    assert "private" not in repr(pair.failure).lower()
    if polarity == "positive":
        assert (language, "negative") not in transport.calls
    other = collection.language_pairs[language == "english"]
    assert other.status == "collected"
    assert other.failure is None


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("failure_kind", "expected_category"),
    [
        ("timeout", "request_timeout"),
        ("transport", "request_transport"),
    ],
)
async def test_http_transport_classifies_without_retaining_raw_failure(
    failure_kind: str,
    expected_category: SteamUserReviewExpectedFailureCategory,
) -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        if failure_kind == "timeout":
            raise httpx.ReadTimeout("private timeout detail", request=request)
        raise httpx.ConnectError("private transport detail", request=request)

    transport = HttpxSteamUserReviewsTransport(transport=httpx.MockTransport(handler))
    with pytest.raises(SteamUserReviewExpectedFailure) as exc_info:
        await transport.fetch_reviews(1145360, "english", "positive")
    failure = exc_info.value
    assert failure.category == expected_category
    assert str(failure) == "The bounded Steam Reviews source failed safely."
    assert failure.__cause__ is None
    assert failure.__context__ is None
    assert failure.response_contract_diagnostic is None
    assert "private" not in repr(failure).lower()
    assert set(failure.__dict__) == {
        "category",
        "response_contract_diagnostic",
    }


@pytest.mark.anyio
async def test_redirect_status_retains_no_status_location_or_body() -> None:
    async def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            302,
            headers={"Location": "https://private.invalid/redirect"},
            content=b"private response body",
        )

    collection = await SteamUserReviewsService(
        HttpxSteamUserReviewsTransport(transport=httpx.MockTransport(handler))
    ).collect(1145360)
    pair = collection.language_pairs[0]
    assert pair.failure == SteamUserReviewPairFailure(
        "english", "positive", "upstream_status"
    )
    serialized = repr(pair)
    assert "302" not in serialized
    assert "Location" not in serialized
    assert "private" not in serialized


def test_projection_contract_is_distinct_after_valid_response(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(reviews_module, "STEAM_REVIEW_SEGMENT_MAX_SCALARS", 1)
    with pytest.raises(SteamUserReviewExpectedFailure) as exc_info:
        project_steam_user_review_response(
            _response([]),
            steam_app_id=1145360,
            language="english",
            polarity="positive",
            retrieved_at=datetime(2026, 8, 9, tzinfo=UTC),
        )
    assert exc_info.value.category == "projection_contract"


@pytest.mark.anyio
@pytest.mark.parametrize("mode", ["empty", "short", "overlong", "unsafe", "duplicate"])
async def test_legal_empty_or_ineligible_pairs_remain_collected(mode: str) -> None:
    class _LegalTransport:
        async def fetch_reviews(
            self,
            _steam_app_id: int,
            language: SteamReviewLanguage,
            polarity: SteamReviewPolarity,
        ) -> SteamUserReviewsHttpResponse:
            voted_up = polarity == "positive"
            meaningful = (
                "A synthetic bounded sample has clear controls and stable pacing."
                if language == "english"
                else "虚构样本描述战斗节奏清晰而且操作反馈稳定流畅"
            )
            items = {
                "empty": [],
                "short": [_item("brief", language=language, voted_up=voted_up)],
                "overlong": [
                    _item("word " * 170, language=language, voted_up=voted_up)
                ],
                "unsafe": [_item("🙂" * 20, language=language, voted_up=voted_up)],
                "duplicate": [
                    _item(meaningful, language=language, voted_up=voted_up),
                    _item(meaningful, language=language, voted_up=voted_up),
                ],
            }[mode]
            return _response(items)

    collection = await SteamUserReviewsService(_LegalTransport()).collect(1145360)
    assert [pair.status for pair in collection.language_pairs] == [
        "collected",
        "collected",
    ]
    assert all(
        pair.failure is None and len(pair.strata) == 2
        for pair in collection.language_pairs
    )
    if mode != "duplicate":
        assert all(
            stratum.counts.projected_count == 0
            for pair in collection.language_pairs
            for stratum in pair.strata
        )


@pytest.mark.anyio
@pytest.mark.parametrize("error_type", [RuntimeError, ValueError, TypeError])
async def test_unexpected_transport_failure_is_not_pair_unavailable(
    error_type: type[Exception],
) -> None:
    class _UnexpectedTransport:
        async def fetch_reviews(
            self,
            _steam_app_id: int,
            _language: SteamReviewLanguage,
            _polarity: SteamReviewPolarity,
        ) -> SteamUserReviewsHttpResponse:
            raise error_type("private internal detail")

    with pytest.raises(error_type):
        await SteamUserReviewsService(_UnexpectedTransport()).collect(1145360)


@pytest.mark.anyio
async def test_unexpected_internal_clock_invariant_is_not_pair_unavailable() -> None:
    class _EmptyTransport:
        async def fetch_reviews(
            self,
            _steam_app_id: int,
            _language: SteamReviewLanguage,
            _polarity: SteamReviewPolarity,
        ) -> SteamUserReviewsHttpResponse:
            return _response([])

    with pytest.raises(ValueError, match="timestamp must be aware UTC"):
        await SteamUserReviewsService(
            _EmptyTransport(), utc_clock=lambda: datetime(2026, 8, 9)
        ).collect(1145360)


def test_pair_result_rejects_impossible_collected_and_unavailable_states() -> None:
    positive = project_steam_user_review_response(
        _response([]),
        steam_app_id=1145360,
        language="english",
        polarity="positive",
        retrieved_at=datetime(2026, 8, 9, tzinfo=UTC),
    )
    with pytest.raises(ValueError, match="Collected Steam Reviews pair"):
        SteamUserReviewPairResult("english", "collected", (positive,))
    with pytest.raises(ValueError, match="Unavailable Steam Reviews pair"):
        SteamUserReviewPairResult("english", "source_unavailable", ())
    with pytest.raises(ValueError, match="Unavailable Steam Reviews pair"):
        SteamUserReviewPairResult(
            "english",
            "source_unavailable",
            (),
            SteamUserReviewPairFailure.for_response_contract(
                "schinese", "positive", "json_syntax"
            ),
        )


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
