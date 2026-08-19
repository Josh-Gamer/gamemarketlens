from __future__ import annotations

import json
from collections.abc import AsyncIterator
from dataclasses import FrozenInstanceError
from datetime import UTC, datetime
from typing import Any, cast, get_args

import httpx
import pytest

import game_market_intel.sources.steam_user_reviews as reviews_module
from game_market_intel.api.igdb_steam_player_feedback_report import (
    player_feedback_item_contract_omission_warnings,
    player_feedback_source_unavailability_warnings,
)
from game_market_intel.sources.steam_user_reviews import (
    STEAM_REVIEWS_MAX_RESPONSE_BYTES,
    HttpxSteamUserReviewsTransport,
    SteamReviewPolarity,
    SteamUserReviewExpectedFailure,
    SteamUserReviewPairFailure,
    SteamUserReviewPairResult,
    SteamUserReviewResponseContractDiagnostic,
    SteamUserReviewResponseContractReason,
    SteamUserReviewResponseContractSubstage,
    SteamUserReviewsHttpResponse,
    SteamUserReviewsService,
    project_steam_user_review_response,
)

_NOW = datetime(2026, 8, 9, tzinfo=UTC)
_EXPECTED_MAPPING: dict[
    SteamUserReviewResponseContractReason, SteamUserReviewResponseContractSubstage
] = {
    "content_encoding": "response_headers",
    "content_type_media": "response_headers",
    "content_type_parameters": "response_headers",
    "content_length_syntax": "response_headers",
    "content_length_declared_limit": "response_body_bounds",
    "streamed_body_limit": "response_body_bounds",
    "response_body_type": "response_body_bounds",
    "response_body_limit": "response_body_bounds",
    "content_length_mismatch": "response_body_bounds",
    "utf8_decode": "json_envelope",
    "json_syntax": "json_envelope",
    "duplicate_json_key": "json_envelope",
    "non_finite_json_number": "json_envelope",
    "top_level_object": "json_envelope",
    "success_field": "json_envelope",
    "reviews_array": "json_envelope",
    "received_item_limit": "json_envelope",
    "cursor_shape": "json_envelope",
    "query_summary_shape": "json_envelope",
    "returned_count": "json_envelope",
    "review_item_object": "review_item_shape",
    "required_fields": "review_item_shape",
    "auxiliary_flag_types": "review_item_shape",
    "language_type_or_value": "review_language_or_polarity",
    "polarity_type_or_value": "review_language_or_polarity",
    "created_timestamp": "review_timestamp",
    "updated_timestamp": "review_timestamp",
    "timestamp_conversion": "review_timestamp",
    "review_text_type": "review_text_bounds",
    "review_text_utf8": "review_text_bounds",
    "review_text_scalar_limit": "review_text_bounds",
    "review_text_byte_limit": "review_text_bounds",
}
_PUBLIC_LABELS: dict[SteamUserReviewResponseContractSubstage, str] = {
    "response_headers": "response-header requirements",
    "response_body_bounds": "response-body limits",
    "json_envelope": "JSON-envelope requirements",
    "review_item_shape": "review-item shape requirements",
    "review_language_or_polarity": "review language-or-polarity requirements",
    "review_timestamp": "review-timestamp requirements",
    "review_text_bounds": "review-text limits",
}


class _AsyncBody(httpx.AsyncByteStream):
    def __init__(self, *chunks: bytes) -> None:
        self._chunks = chunks

    async def __aiter__(self) -> AsyncIterator[bytes]:
        for chunk in self._chunks:
            yield chunk


def _raw_response(
    body: bytes,
    *,
    content_type: str | None = "application/json; charset=utf-8",
    content_encoding: str | None = "identity",
    content_length: str | None = None,
) -> SteamUserReviewsHttpResponse:
    return SteamUserReviewsHttpResponse(
        status_code=200,
        content_type=content_type,
        content_encoding=content_encoding,
        content_length=str(len(body)) if content_length is None else content_length,
        body=body,
    )


def _project(response: SteamUserReviewsHttpResponse) -> None:
    project_steam_user_review_response(
        response,
        steam_app_id=1_145_360,
        language="english",
        polarity="positive",
        retrieved_at=_NOW,
    )


def _assert_reason(
    response: SteamUserReviewsHttpResponse,
    expected: SteamUserReviewResponseContractReason,
) -> SteamUserReviewExpectedFailure:
    with pytest.raises(SteamUserReviewExpectedFailure) as exc_info:
        _project(response)
    failure = exc_info.value
    assert failure.category == "response_contract"
    assert failure.response_contract_diagnostic is not None
    assert failure.response_contract_diagnostic.reason == expected
    assert failure.response_contract_diagnostic.substage == _EXPECTED_MAPPING[expected]
    assert str(failure) == "The bounded Steam Reviews source failed safely."
    assert failure.__cause__ is None
    assert failure.__context__ is None
    assert expected not in repr(failure)
    return failure


def _valid_item() -> dict[str, object]:
    return {
        "language": "english",
        "review": "A synthetic bounded review has clear controls and stable pacing.",
        "timestamp_created": 1_700_000_000,
        "timestamp_updated": 1_700_000_100,
        "voted_up": True,
        "steam_purchase": True,
        "received_for_free": False,
        "written_during_early_access": False,
    }


def _reviews_response(reviews: list[object]) -> SteamUserReviewsHttpResponse:
    body = json.dumps(
        {
            "success": 1,
            "reviews": reviews,
            "cursor": "unused",
            "query_summary": {"num_reviews": len(reviews)},
        },
        ensure_ascii=True,
    ).encode("utf-8")
    return _raw_response(body)


def test_reason_and_substage_literals_are_exact_and_mapping_is_exhaustive() -> None:
    assert set(get_args(SteamUserReviewResponseContractReason)) == set(
        _EXPECTED_MAPPING
    )
    assert set(get_args(SteamUserReviewResponseContractSubstage)) == set(_PUBLIC_LABELS)
    assert set(_EXPECTED_MAPPING.values()) == set(_PUBLIC_LABELS)
    for reason, substage in _EXPECTED_MAPPING.items():
        diagnostic = SteamUserReviewResponseContractDiagnostic(reason)
        assert (diagnostic.reason, diagnostic.substage) == (reason, substage)
        with pytest.raises(FrozenInstanceError):
            cast(Any, diagnostic).reason = "json_syntax"

    constructor = cast(Any, SteamUserReviewResponseContractDiagnostic)
    with pytest.raises(ValueError, match="reason is invalid"):
        constructor("unknown")
    with pytest.raises(TypeError):
        constructor("json_syntax", substage="response_headers")


def test_exception_and_pair_diagnostic_invariants_fail_closed() -> None:
    diagnostic = SteamUserReviewResponseContractDiagnostic("json_syntax")
    with pytest.raises(ValueError, match="diagnostic is invalid"):
        SteamUserReviewExpectedFailure("response_contract")
    with pytest.raises(ValueError, match="diagnostic is invalid"):
        SteamUserReviewExpectedFailure(
            "request_timeout", response_contract_diagnostic=diagnostic
        )
    with pytest.raises(ValueError, match="pair failure is invalid"):
        SteamUserReviewPairFailure("english", "positive", "response_contract")
    with pytest.raises(ValueError, match="pair failure is invalid"):
        SteamUserReviewPairFailure("english", "positive", "request_timeout", diagnostic)

    failure = SteamUserReviewExpectedFailure.for_response_contract("json_syntax")
    pair = SteamUserReviewPairFailure.for_response_contract(
        "english", "positive", "json_syntax"
    )
    assert failure.response_contract_diagnostic == diagnostic
    assert pair.response_contract_diagnostic == diagnostic
    assert "json_syntax" not in repr(failure)
    assert "json_syntax" not in repr(pair)


@pytest.mark.parametrize(
    ("content_encoding", "content_type", "content_length", "reason"),
    (
        ("gzip", "application/json", "26", "content_encoding"),
        ("identity", None, "26", "content_type_media"),
        ("identity", "text/plain", "26", "content_type_media"),
        (
            "identity",
            "application/json; charset=latin-1",
            "26",
            "content_type_parameters",
        ),
        (
            "identity",
            "application/json; charset=utf-8; version=1",
            "26",
            "content_type_parameters",
        ),
        ("identity", "application/json", "not-a-number", "content_length_syntax"),
        (
            "identity",
            "application/json",
            str(STEAM_REVIEWS_MAX_RESPONSE_BYTES + 1),
            "content_length_declared_limit",
        ),
    ),
)
def test_header_rejections_have_exact_reasons(
    content_encoding: str,
    content_type: str | None,
    content_length: str,
    reason: SteamUserReviewResponseContractReason,
) -> None:
    _assert_reason(
        _raw_response(
            b'{"success":1,"reviews":[]}',
            content_encoding=content_encoding,
            content_type=content_type,
            content_length=content_length,
        ),
        reason,
    )


def test_private_body_type_limit_and_projection_mismatch_are_distinct() -> None:
    valid = b'{"success":1,"reviews":[]}'
    typed = SteamUserReviewsHttpResponse(
        200,
        "application/json",
        "identity",
        None,
        cast(Any, bytearray(valid)),
    )
    _assert_reason(typed, "response_body_type")
    _assert_reason(
        SteamUserReviewsHttpResponse(
            200,
            "application/json",
            "identity",
            None,
            b"x" * (STEAM_REVIEWS_MAX_RESPONSE_BYTES + 1),
        ),
        "response_body_limit",
    )
    _assert_reason(
        _raw_response(valid, content_length=str(len(valid) + 1)),
        "content_length_mismatch",
    )


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("headers", "chunks", "reason"),
    (
        (
            {"Content-Type": "application/json"},
            (b"x" * (STEAM_REVIEWS_MAX_RESPONSE_BYTES + 1),),
            "streamed_body_limit",
        ),
        (
            {"Content-Type": "application/json", "Content-Length": "3"},
            (b"{}",),
            "content_length_mismatch",
        ),
    ),
)
async def test_transport_body_defenses_have_exact_reasons(
    headers: dict[str, str],
    chunks: tuple[bytes, ...],
    reason: SteamUserReviewResponseContractReason,
) -> None:
    async def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers=headers, stream=_AsyncBody(*chunks))

    transport = HttpxSteamUserReviewsTransport(transport=httpx.MockTransport(handler))
    with pytest.raises(SteamUserReviewExpectedFailure) as exc_info:
        await transport.fetch_reviews(1_145_360, "english", "positive")
    failure = exc_info.value
    assert failure.response_contract_diagnostic is not None
    assert failure.response_contract_diagnostic.reason == reason
    assert failure.__cause__ is None
    assert failure.__context__ is None


_JSON_CASES: tuple[tuple[bytes, SteamUserReviewResponseContractReason], ...] = (
    (b"\xff", "utf8_decode"),
    (b"{", "json_syntax"),
    (b'{"success":1,"success":1,"reviews":[]}', "duplicate_json_key"),
    (b'{"success":NaN,"reviews":[]}', "non_finite_json_number"),
    (b"[]", "top_level_object"),
    (b'{"reviews":[]}', "success_field"),
    (b'{"success":true,"reviews":[]}', "success_field"),
    (b'{"success":1}', "reviews_array"),
    (b'{"success":1,"reviews":{}}', "reviews_array"),
    (
        json.dumps({"success": 1, "reviews": [{}] * 21}).encode("utf-8"),
        "received_item_limit",
    ),
    (b'{"success":1,"reviews":[],"cursor":1}', "cursor_shape"),
    (b'{"success":1,"reviews":[],"query_summary":[]}', "query_summary_shape"),
    (
        b'{"success":1,"reviews":[],"query_summary":{"num_reviews":true}}',
        "returned_count",
    ),
    (
        b'{"success":1,"reviews":[],"query_summary":{"num_reviews":1}}',
        "returned_count",
    ),
)


@pytest.mark.parametrize(("body", "reason"), _JSON_CASES)
def test_json_envelope_rejections_have_exact_reasons(
    body: bytes, reason: SteamUserReviewResponseContractReason
) -> None:
    _assert_reason(_raw_response(body), reason)


def _invalid_item_response(case: str) -> SteamUserReviewsHttpResponse:
    item = _valid_item()
    if case == "review_item_object":
        return _reviews_response([1])
    if case == "required_fields":
        del item["language"]
    elif case == "language_type_or_value":
        item["language"] = 1
    elif case == "review_text_type":
        item["review"] = 1
    elif case == "review_text_utf8":
        item["review"] = "\ud800"
    elif case == "created_timestamp":
        item["timestamp_created"] = 0
    elif case == "updated_timestamp":
        item["timestamp_updated"] = 1
    elif case == "auxiliary_flag_types":
        item["steam_purchase"] = 1
    elif case == "polarity_type_or_value":
        item["voted_up"] = 1
    elif case == "review_text_scalar_limit":
        item["review"] = "x" * 8_001
    elif case == "review_text_byte_limit":
        item["review"] = "界界界"
    elif case == "timestamp_conversion":
        item["timestamp_created"] = 10**100
        item["timestamp_updated"] = 10**100
    else:
        raise AssertionError("Unknown synthetic item case.")
    return _reviews_response([item])


@pytest.mark.parametrize(
    ("case", "reason"),
    tuple(
        (reason, reason)
        for reason in (
            "review_item_object",
            "required_fields",
            "language_type_or_value",
            "review_text_type",
            "review_text_utf8",
            "created_timestamp",
            "updated_timestamp",
            "auxiliary_flag_types",
            "polarity_type_or_value",
            "review_text_scalar_limit",
            "review_text_byte_limit",
            "timestamp_conversion",
        )
    ),
)
def test_item_rejections_have_exact_reasons(
    case: str,
    reason: SteamUserReviewResponseContractReason,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    if case == "review_text_byte_limit":
        monkeypatch.setattr(reviews_module, "STEAM_REVIEW_RECEIVE_BYTES", 8)
    _assert_reason(_invalid_item_response(case), reason)


@pytest.mark.parametrize(
    "field",
    (
        "language",
        "review",
        "timestamp_created",
        "timestamp_updated",
        "voted_up",
        "steam_purchase",
        "received_for_free",
        "written_during_early_access",
    ),
)
def test_each_consumed_required_field_has_the_required_fields_reason(
    field: str,
) -> None:
    item = _valid_item()
    del item[field]
    _assert_reason(_reviews_response([item]), "required_fields")


@pytest.mark.parametrize("value", (1, None))
def test_language_wrong_types_keep_one_exact_reason(value: object) -> None:
    item = _valid_item()
    item["language"] = value
    _assert_reason(_reviews_response([item]), "language_type_or_value")


@pytest.mark.parametrize(
    "field",
    ("steam_purchase", "received_for_free", "written_during_early_access"),
)
def test_each_auxiliary_flag_type_has_one_reason(field: str) -> None:
    item = _valid_item()
    item[field] = 1
    _assert_reason(_reviews_response([item]), "auxiliary_flag_types")


@pytest.mark.parametrize("value", (1, None))
def test_polarity_wrong_types_keep_one_exact_reason(value: object) -> None:
    item = _valid_item()
    item["voted_up"] = value
    _assert_reason(_reviews_response([item]), "polarity_type_or_value")


@pytest.mark.parametrize(
    ("field", "value", "reason"),
    (
        ("timestamp_created", True, "created_timestamp"),
        ("timestamp_created", 0, "created_timestamp"),
        ("timestamp_updated", True, "updated_timestamp"),
        ("timestamp_updated", 1, "updated_timestamp"),
    ),
)
def test_timestamp_type_and_value_checks_have_exact_reasons(
    field: str,
    value: object,
    reason: SteamUserReviewResponseContractReason,
) -> None:
    item = _valid_item()
    item[field] = value
    _assert_reason(_reviews_response([item]), reason)


@pytest.mark.parametrize(
    ("first_case", "later_mutations", "reason"),
    (
        ("required_fields", {"review": 1}, "required_fields"),
        (
            "language_type_or_value",
            {"review": 1},
            "language_type_or_value",
        ),
        ("review_text_type", {"timestamp_created": 0}, "review_text_type"),
        ("review_text_utf8", {"timestamp_created": 0}, "review_text_utf8"),
        ("created_timestamp", {"timestamp_updated": 0}, "created_timestamp"),
        ("updated_timestamp", {"steam_purchase": 1}, "updated_timestamp"),
        ("auxiliary_flag_types", {"voted_up": False}, "auxiliary_flag_types"),
        (
            "polarity_type_or_value",
            {"review": "x" * 8_001},
            "polarity_type_or_value",
        ),
        (
            "review_text_scalar_limit",
            {},
            "review_text_scalar_limit",
        ),
    ),
)
def test_multi_defect_items_preserve_the_fixed_validation_order(
    first_case: str,
    later_mutations: dict[str, object],
    reason: SteamUserReviewResponseContractReason,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    item = _valid_item()
    if first_case == "required_fields":
        del item["language"]
    elif first_case == "language_type_or_value":
        item["language"] = 1
    elif first_case == "review_text_type":
        item["review"] = 1
    elif first_case == "review_text_utf8":
        item["review"] = "\ud800"
    elif first_case == "created_timestamp":
        item["timestamp_created"] = 0
    elif first_case == "updated_timestamp":
        item["timestamp_updated"] = 1
    elif first_case == "auxiliary_flag_types":
        item["steam_purchase"] = 1
    elif first_case == "polarity_type_or_value":
        item["voted_up"] = 1
    elif first_case == "review_text_scalar_limit":
        item["review"] = "x" * 8_001
        monkeypatch.setattr(reviews_module, "STEAM_REVIEW_RECEIVE_BYTES", 1)
    else:
        raise AssertionError("Unknown validation-order case.")
    item.update(later_mutations)
    _assert_reason(_reviews_response([item]), reason)


def test_unexpected_json_hook_type_error_remains_internal(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def unexpected(_pairs: list[tuple[str, object]]) -> dict[str, object]:
        raise TypeError("synthetic internal error")

    monkeypatch.setattr(reviews_module, "_unique_object", unexpected)
    with pytest.raises(TypeError, match="synthetic internal error"):
        _project(_raw_response(b'{"success":1,"reviews":[]}'))


@pytest.mark.anyio
async def test_pair_atomicity_carries_private_diagnostic_without_repr_disclosure() -> (
    None
):
    class _Transport:
        async def fetch_reviews(
            self, _steam_app_id: int, language: str, polarity: str
        ) -> SteamUserReviewsHttpResponse:
            del language, polarity
            raise SteamUserReviewExpectedFailure.for_response_contract(
                "duplicate_json_key"
            )

    collection = await SteamUserReviewsService(cast(Any, _Transport())).collect(
        1_145_360
    )
    first = collection.language_pairs[0]
    assert first.status == "source_unavailable"
    assert first.strata == ()
    assert first.failure is not None
    assert first.failure.response_contract_diagnostic is not None
    assert first.failure.response_contract_diagnostic.reason == "duplicate_json_key"
    assert "duplicate_json_key" not in repr(first)


@pytest.mark.parametrize(
    "substage",
    tuple(get_args(SteamUserReviewResponseContractSubstage)),
)
def test_same_substage_reasons_have_one_exact_public_warning(
    substage: SteamUserReviewResponseContractSubstage,
) -> None:
    reasons = [
        reason for reason, owner in _EXPECTED_MAPPING.items() if owner == substage
    ]
    projected = {
        player_feedback_source_unavailability_warnings(
            (
                SteamUserReviewPairResult(
                    "english",
                    "source_unavailable",
                    (),
                    SteamUserReviewPairFailure.for_response_contract(
                        "english", "negative", reason
                    ),
                ),
            )
        )
        for reason in reasons
    }
    expected_message = (
        "The English Steam review pair was unavailable because its negative stratum "
        f"did not satisfy the bounded {_PUBLIC_LABELS[substage]}. The pair was "
        "omitted atomically."
    )
    assert projected == {(("steam_review_pair_unavailable", expected_message),)}
    serialized = json.dumps(tuple(projected), ensure_ascii=False)
    assert not any(reason in serialized for reason in reasons)
    assert substage not in serialized


@pytest.mark.parametrize(
    ("category", "message"),
    (
        (
            "request_timeout",
            "The English Steam review pair was unavailable because its negative "
            "stratum request timed out. The pair was omitted atomically.",
        ),
        (
            "request_transport",
            "The English Steam review pair was unavailable because its negative "
            "stratum request did not complete safely. The pair was omitted atomically.",
        ),
        (
            "upstream_status",
            "The English Steam review pair was unavailable because its negative "
            "stratum upstream response was unsuccessful. The pair was omitted "
            "atomically.",
        ),
        (
            "projection_contract",
            "The English Steam review pair was unavailable because its negative "
            "stratum response did not satisfy the bounded projection contract. The "
            "pair was omitted atomically.",
        ),
    ),
)
def test_non_response_warning_messages_remain_byte_identical(
    category: Any, message: str
) -> None:
    pair = SteamUserReviewPairResult(
        "english",
        "source_unavailable",
        (),
        SteamUserReviewPairFailure("english", "negative", category),
    )
    assert player_feedback_source_unavailability_warnings((pair,)) == (
        ("steam_review_pair_unavailable", message),
    )


@pytest.mark.parametrize(
    ("language", "polarity", "count", "display_language", "item_noun", "pronoun"),
    (
        ("english", "positive", 1, "English", "item", "its"),
        ("english", "negative", 2, "English", "items", "their"),
        ("schinese", "positive", 1, "Simplified Chinese", "item", "its"),
        ("schinese", "negative", 2, "Simplified Chinese", "items", "their"),
    ),
)
def test_item_contract_omission_warning_category_and_text_are_exact(
    language: Any,
    polarity: Any,
    count: int,
    display_language: str,
    item_noun: str,
    pronoun: str,
) -> None:
    mismatch_items = []
    for index in range(count):
        item = _valid_item()
        item["language"] = "schinese" if language == "english" else "english"
        item["review"] = (
            f"Synthetic mismatched review item number {index} remains bounded."
        )
        item["voted_up"] = polarity != "positive"
        mismatch_items.append(item)
    lawful = _valid_item()
    lawful["language"] = language
    lawful["voted_up"] = polarity == "positive"
    stratum = project_steam_user_review_response(
        _reviews_response([*mismatch_items, lawful]),
        steam_app_id=1_145_360,
        language=language,
        polarity=polarity,
        retrieved_at=_NOW,
    )
    other_polarity: SteamReviewPolarity = (
        "negative" if polarity == "positive" else "positive"
    )
    other = _valid_item()
    other["language"] = language
    other["voted_up"] = other_polarity == "positive"
    other_stratum = project_steam_user_review_response(
        _reviews_response([other]),
        steam_app_id=1_145_360,
        language=language,
        polarity=other_polarity,
        retrieved_at=_NOW,
    )
    strata = (
        (stratum, other_stratum) if polarity == "positive" else (other_stratum, stratum)
    )
    warnings = player_feedback_item_contract_omission_warnings(
        (SteamUserReviewPairResult(language, "collected", strata),)
    )
    assert warnings == (
        (
            "steam_review_item_contract_omission",
            f"The {display_language} {polarity} Steam review stratum omitted "
            f"{count} returned {item_noun} because {pronoun} language or "
            "recommendation polarity did not match the requested stratum. Only "
            "matching items remained eligible for projection.",
        ),
    )


def test_item_contract_omission_warning_order_is_stratum_order() -> None:
    pairs = []
    for language in ("english", "schinese"):
        strata = []
        for polarity in ("positive", "negative"):
            mismatch = _valid_item()
            mismatch["language"] = "schinese" if language == "english" else "english"
            mismatch["voted_up"] = polarity != "positive"
            lawful = _valid_item()
            lawful["language"] = language
            lawful["voted_up"] = polarity == "positive"
            strata.append(
                project_steam_user_review_response(
                    _reviews_response([mismatch, lawful]),
                    steam_app_id=1_145_360,
                    language=language,
                    polarity=polarity,
                    retrieved_at=_NOW,
                )
            )
        pairs.append(SteamUserReviewPairResult(language, "collected", tuple(strata)))

    warnings = player_feedback_item_contract_omission_warnings(tuple(pairs))
    assert [message.split(" Steam review", 1)[0] for _, message in warnings] == [
        "The English positive",
        "The English negative",
        "The Simplified Chinese positive",
        "The Simplified Chinese negative",
    ]


def test_final_projected_segment_bound_stays_projection_contract_only(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(reviews_module, "STEAM_REVIEW_SEGMENT_MAX_SCALARS", 1)
    with pytest.raises(SteamUserReviewExpectedFailure) as exc_info:
        _project(_reviews_response([]))
    failure = exc_info.value
    assert failure.category == "projection_contract"
    assert failure.response_contract_diagnostic is None
