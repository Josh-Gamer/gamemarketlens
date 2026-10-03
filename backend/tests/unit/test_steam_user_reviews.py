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
    SteamUserReviewResponseContractReason,
    SteamUserReviewsCancelled,
    SteamUserReviewsHttpResponse,
    SteamUserReviewsService,
    SteamUserReviewsTimeout,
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


def _lawful_text(language: SteamReviewLanguage, index: int) -> str:
    if language == "english":
        return f"Synthetic bounded sample {index} has stable tactical response detail."
    return f"合成样本{index}描述战斗节奏清晰而且操作反馈稳定流畅"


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


_MODERATION_NOTICE = (
    "This review has been automatically flagged for containing potentially harmful "
    "content and the review text has been hidden as a result."
)


@pytest.mark.parametrize("language", ["english", "schinese"])
@pytest.mark.parametrize("polarity", ["positive", "negative"])
@pytest.mark.parametrize("form", ["plain", "italic", "spaced_upper"])
def test_moderation_notice_is_not_player_evidence_or_a_sample_slot(
    language: SteamReviewLanguage, polarity: SteamReviewPolarity, form: str
) -> None:
    notice = _MODERATION_NOTICE
    if form == "italic":
        notice = f"[i]{notice}[/i]"
    elif form == "spaced_upper":
        notice = "  [I] " + notice.upper().replace(" ", "  ") + " [/I]  "
    texts = [_lawful_text(language, index) for index in range(5)]
    projection = project_steam_user_review_response(
        _response(
            [
                _item(text, language=language, voted_up=polarity == "positive")
                for text in [notice, *texts]
            ]
        ),
        steam_app_id=1145360,
        language=language,
        polarity=polarity,
        retrieved_at=datetime(2026, 10, 3, tzinfo=UTC),
    )
    counts = projection.counts
    assert counts.received_count == 6
    assert counts.unsafe_omitted_count == 1
    assert counts.eligible_count == 5
    assert counts.projected_count == 4
    assert counts.segment_bound_omitted_count == 1
    assert counts.duplicate_omitted_count == 0
    assert counts.short_omitted_count == counts.overlong_omitted_count == 0
    assert counts.language_or_polarity_mismatch_omitted_count == 0
    assert [item.text for item in projection.items] == texts[:4]
    assert "automatically flagged" not in projection.canonical_content_text().lower()


@pytest.mark.parametrize(
    "text",
    [
        "The moderation system hid my review, but the farming controls feel great.",
        "I saw this message: " + _MODERATION_NOTICE + " The combat is still fun.",
        "[i]" + _MODERATION_NOTICE + "[/i] I disagree with this moderation result.",
    ],
)
def test_moderation_discussion_is_not_keyword_filtered(text: str) -> None:
    projection = project_steam_user_review_response(
        _response([_item(text)]),
        steam_app_id=1145360,
        language="english",
        polarity="positive",
        retrieved_at=datetime(2026, 10, 3, tzinfo=UTC),
    )
    assert projection.counts.unsafe_omitted_count == 0
    assert projection.counts.projected_count == 1
    assert projection.items[0].text == text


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
        ("language", 1),
        ("review", 1),
        ("timestamp_created", True),
        ("timestamp_created", 0),
        ("timestamp_created", 10**30),
        ("timestamp_updated", 1_699_999_999),
        ("voted_up", 1),
        ("received_for_free", 0),
        ("written_during_early_access", None),
    ],
)
def test_each_malformed_used_field_rejects_the_response(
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


@pytest.mark.parametrize("language", ("english", "schinese"))
@pytest.mark.parametrize("polarity", ("positive", "negative"))
@pytest.mark.parametrize("mismatch_kind", ("language", "polarity"))
def test_type_correct_item_mismatch_is_omitted_locally_for_every_stratum(
    language: SteamReviewLanguage,
    polarity: SteamReviewPolarity,
    mismatch_kind: str,
) -> None:
    expected_vote = polarity == "positive"
    mismatch = _item(
        "Synthetic quarantined provider item must never become evidence.",
        language=language,
        voted_up=expected_vote,
    )
    if mismatch_kind == "language":
        mismatch["language"] = "schinese" if language == "english" else "english"
    else:
        mismatch["voted_up"] = not expected_vote
    projection = project_steam_user_review_response(
        _response(
            [
                _item(
                    _lawful_text(language, 1), language=language, voted_up=expected_vote
                ),
                mismatch,
                _item(
                    _lawful_text(language, 2), language=language, voted_up=expected_vote
                ),
            ]
        ),
        steam_app_id=1145360,
        language=language,
        polarity=polarity,
        retrieved_at=datetime(2026, 8, 20, tzinfo=UTC),
    )

    assert [item.text for item in projection.items] == [
        _lawful_text(language, 1),
        _lawful_text(language, 2),
    ]
    assert [item.locator for item in projection.items] == [
        f"reviews[{language}:{polarity}:01]",
        f"reviews[{language}:{polarity}:02]",
    ]
    counts = projection.counts
    assert counts.received_count == 3
    assert counts.language_or_polarity_mismatch_omitted_count == 1
    assert counts.eligible_count == counts.projected_count == 2
    assert (
        counts.short_omitted_count
        == counts.overlong_omitted_count
        == counts.unsafe_omitted_count
        == counts.duplicate_omitted_count
        == counts.segment_bound_omitted_count
        == 0
    )
    canonical = projection.canonical_dict()
    assert "language_or_polarity_mismatch_omitted_count" not in str(canonical)
    assert "quarantined provider item" not in str(canonical)


def test_item_with_both_language_and_polarity_mismatch_is_counted_once() -> None:
    projection = project_steam_user_review_response(
        _response(
            [
                _item(
                    "Synthetic doubly mismatched item remains quarantined.",
                    language="schinese",
                    voted_up=False,
                ),
                _item(_lawful_text("english", 1)),
            ]
        ),
        steam_app_id=1145360,
        language="english",
        polarity="positive",
        retrieved_at=datetime(2026, 8, 20, tzinfo=UTC),
    )

    assert projection.counts.received_count == 2
    assert projection.counts.language_or_polarity_mismatch_omitted_count == 1
    assert projection.counts.eligible_count == 1
    assert [item.text for item in projection.items] == [_lawful_text("english", 1)]


@pytest.mark.parametrize("mismatch_positions", ((0,), (1,), (3,), (0, 2)))
def test_item_mismatch_preserves_survivor_order_and_contiguous_locators(
    mismatch_positions: tuple[int, ...],
) -> None:
    returned = [_item(_lawful_text("english", index + 1)) for index in range(4)]
    for index in mismatch_positions:
        returned[index]["language"] = "schinese"
    projection = project_steam_user_review_response(
        _response(returned),
        steam_app_id=1145360,
        language="english",
        polarity="positive",
        retrieved_at=datetime(2026, 8, 20, tzinfo=UTC),
    )
    expected_texts = [
        _lawful_text("english", index + 1)
        for index in range(4)
        if index not in mismatch_positions
    ]

    assert [item.text for item in projection.items] == expected_texts
    assert [item.locator for item in projection.items] == [
        f"reviews[english:positive:{index:02d}]"
        for index in range(1, len(expected_texts) + 1)
    ]
    assert projection.counts.language_or_polarity_mismatch_omitted_count == len(
        mismatch_positions
    )


@pytest.mark.parametrize(
    ("case", "reason"),
    (
        ("missing", "required_fields"),
        ("language_type", "language_type_or_value"),
        ("polarity_type", "polarity_type_or_value"),
        ("review_type", "review_text_type"),
        ("review_utf8", "review_text_utf8"),
        ("created_type", "created_timestamp"),
        ("updated_order", "updated_timestamp"),
        ("auxiliary_type", "auxiliary_flag_types"),
        ("receive_scalar", "review_text_scalar_limit"),
        ("receive_bytes", "review_text_byte_limit"),
        ("timestamp_conversion", "timestamp_conversion"),
    ),
)
def test_item_mismatch_cannot_hide_a_structural_failure(
    case: str,
    reason: SteamUserReviewResponseContractReason,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    value = _item(
        "Synthetic mismatched item with an independent structural defect.",
        language="schinese",
        voted_up=False,
    )
    if case == "missing":
        del value["review"]
    elif case == "language_type":
        value["language"] = 1
    elif case == "polarity_type":
        value["voted_up"] = 1
    elif case == "review_type":
        value["review"] = 1
    elif case == "review_utf8":
        value["review"] = "\ud800"
    elif case == "created_type":
        value["timestamp_created"] = True
    elif case == "updated_order":
        value["timestamp_updated"] = 1
    elif case == "auxiliary_type":
        value["steam_purchase"] = 1
    elif case == "receive_scalar":
        value["review"] = "x" * 8_001
    elif case == "receive_bytes":
        value["review"] = "界界界"
        monkeypatch.setattr(reviews_module, "STEAM_REVIEW_RECEIVE_BYTES", 8)
    elif case == "timestamp_conversion":
        value["timestamp_created"] = 10**100
        value["timestamp_updated"] = 10**100
    else:
        raise AssertionError("Unknown synthetic structural case.")
    if case == "review_utf8":
        body = json.dumps(
            {
                "success": 1,
                "reviews": [value],
                "query_summary": {"num_reviews": 1},
            }
        ).encode("utf-8")
        response = _raw_response(body)
    else:
        response = _response([value])

    with pytest.raises(SteamUserReviewExpectedFailure) as exc_info:
        project_steam_user_review_response(
            response,
            steam_app_id=1145360,
            language="english",
            polarity="positive",
            retrieved_at=datetime(2026, 8, 20, tzinfo=UTC),
        )
    diagnostic = exc_info.value.response_contract_diagnostic
    assert exc_info.value.category == "response_contract"
    assert diagnostic is not None
    assert diagnostic.reason == reason


def test_mismatch_count_has_exact_accounting_and_stays_private() -> None:
    lawful = [_item(_lawful_text("english", index)) for index in range(1, 6)]
    projection = project_steam_user_review_response(
        _response(
            [
                _item(
                    "Synthetic mismatched item remains private.", language="schinese"
                ),
                _item("short"),
                _item("Synthetic " + "long " * 170),
                _item("Synthetic unsafe \u0001 item still has several words."),
                *lawful,
                _item(_lawful_text("english", 1)),
            ]
        ),
        steam_app_id=1145360,
        language="english",
        polarity="positive",
        retrieved_at=datetime(2026, 8, 20, tzinfo=UTC),
    )

    counts = projection.counts
    assert counts.received_count == 10
    assert counts.language_or_polarity_mismatch_omitted_count == 1
    assert counts.short_omitted_count == 1
    assert counts.overlong_omitted_count == 1
    assert counts.unsafe_omitted_count == 1
    assert counts.duplicate_omitted_count == 1
    assert counts.eligible_count == 5
    assert counts.projected_count == 4
    assert counts.segment_bound_omitted_count == 1
    assert counts.received_count == (
        counts.language_or_polarity_mismatch_omitted_count
        + counts.short_omitted_count
        + counts.overlong_omitted_count
        + counts.unsafe_omitted_count
        + counts.duplicate_omitted_count
        + counts.eligible_count
    )
    assert counts.eligible_count == (
        counts.projected_count + counts.segment_bound_omitted_count
    )
    assert "language_or_polarity_mismatch_omitted_count" not in json.dumps(
        projection.canonical_dict(), ensure_ascii=False
    )
    assert "language_or_polarity_mismatch_omitted_count" not in repr(projection)
    assert "mismatched item remains private" not in repr(projection)


def test_twenty_mismatched_items_produce_a_collected_zero_survivor_stratum() -> None:
    projection = project_steam_user_review_response(
        _response(
            [
                _item(
                    f"Synthetic quarantined item {index} contains bounded detail.",
                    language="schinese",
                    voted_up=False,
                )
                for index in range(20)
            ]
        ),
        steam_app_id=1145360,
        language="english",
        polarity="positive",
        retrieved_at=datetime(2026, 8, 20, tzinfo=UTC),
    )

    assert projection.items == ()
    assert projection.counts.received_count == 20
    assert projection.counts.language_or_polarity_mismatch_omitted_count == 20
    assert projection.counts.eligible_count == projection.counts.projected_count == 0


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
async def test_item_mismatches_leave_both_language_pairs_collected() -> None:
    class _ItemMismatchTransport(_PairAtomicTransport):
        async def fetch_reviews(
            self,
            steam_app_id: int,
            language: Literal["english", "schinese"],
            polarity: Literal["positive", "negative"],
        ) -> SteamUserReviewsHttpResponse:
            del steam_app_id
            self.calls.append((language, polarity))
            if (language, polarity) == ("english", "positive"):
                return _response(
                    [
                        _item(
                            "Synthetic mismatched item leaves this stratum empty.",
                            language="schinese",
                            voted_up=False,
                        )
                    ]
                )
            return _response(
                [
                    _item(
                        _lawful_text(language, 1),
                        language=language,
                        voted_up=polarity == "positive",
                    )
                ]
            )

    transport = _ItemMismatchTransport()
    collection = await SteamUserReviewsService(transport).collect(1145360)

    assert transport.calls == [
        ("english", "positive"),
        ("english", "negative"),
        ("schinese", "positive"),
        ("schinese", "negative"),
    ]
    assert [pair.status for pair in collection.language_pairs] == [
        "collected",
        "collected",
    ]
    assert len(collection.collected_strata) == 4
    english_positive = collection.language_pairs[0].strata[0]
    assert english_positive.items == ()
    assert english_positive.counts.language_or_polarity_mismatch_omitted_count == 1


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
@pytest.mark.parametrize(
    "mode", ["empty", "short", "overlong", "unsafe", "moderation", "duplicate"]
)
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
                "moderation": [
                    _item(_MODERATION_NOTICE, language=language, voted_up=voted_up)
                ],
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
    with pytest.raises(SteamUserReviewsTimeout) as deadline:
        await SteamUserReviewsService(
            transport,
            monotonic_clock=lambda: next(times),
        ).collect(1145360)
    assert isinstance(deadline.value, TimeoutError)
    assert transport.calls == []
