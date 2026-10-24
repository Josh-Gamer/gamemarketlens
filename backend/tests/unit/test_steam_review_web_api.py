"""Versioned Steam review migration; synthetic wire only, no live acceptance."""

from __future__ import annotations

import asyncio
import json
from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING

import httpx
import pytest

from game_market_intel.research_reports.joint_contract import (
    JointScope,
    JointStop,
    Stream,
)
from game_market_intel.research_reports.joint_report import JointReportExport
from game_market_intel.services.joint_execution import JointExecution
from game_market_intel.services.joint_game_evidence import JointInsufficientResult
from game_market_intel.sources.joint_request_boundary import request_boundary
from game_market_intel.sources.joint_transport import JointSourceTransport
from game_market_intel.sources.steam_user_reviews import (
    STEAM_REVIEWS_WEB_API,
    HttpxSteamUserReviewsTransport,
    SteamReviewLanguage,
    SteamReviewPolarity,
    SteamUserReviewExpectedFailure,
    SteamUserReviewsCollection,
    SteamUserReviewsHttpResponse,
    SteamUserReviewsService,
    project_steam_user_review_response,
    steam_reviews_request_url,
)
from game_market_intel.storage.postgresql.joint_sources import JointRun
from tools.verification.joint_fixtures import JointFixtures
from tools.verification.offline_source_transport import source_transports

if TYPE_CHECKING:
    import test_joint_source_matrix as matrix
    from test_joint_game_evidence import (
        GRANT,
        MANIFEST,
        NOW,
        OWNER,
        RUN,
        SyntheticAdmission,
        scope,
    )
    from test_steam_user_reviews import _item, _lawful_text
else:
    from tests.unit import test_joint_source_matrix as matrix
    from tests.unit.test_joint_game_evidence import (
        GRANT,
        MANIFEST,
        NOW,
        OWNER,
        RUN,
        SyntheticAdmission,
        scope,
    )
    from tests.unit.test_steam_user_reviews import _item, _lawful_text

NEW_STRATA = "english_schinese_positive_negative_first20_keep4_web_api_v1"


def new_scope(requested: tuple[Stream, ...] = ("steam_reviews",)) -> JointScope:
    data = scope(requested).model_dump(mode="json")
    data["review_strata"] = NEW_STRATA
    return JointScope.model_validate_json(json.dumps(data))


def response_for(payload: object, status: int = 200) -> SteamUserReviewsHttpResponse:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    return SteamUserReviewsHttpResponse(
        status, "application/json", "identity", str(len(body)), body, "web_api_v1"
    )


def project(response: SteamUserReviewsHttpResponse) -> object:
    return project_steam_user_review_response(
        response,
        steam_app_id=123456,
        language="english",
        polarity="positive",
        retrieved_at=NOW,
    )


def test_old_scope_roundtrip_and_protocol_are_independent() -> None:
    original = scope()
    saved = original.model_dump_json()
    reopened = JointScope.model_validate_json(saved)
    assert reopened.model_dump_json() == saved
    assert reopened.sha256 == original.sha256
    assert new_scope().sha256 != scope(("steam_reviews",)).sha256
    legacy_url = steam_reviews_request_url(123456, "english", "positive")
    new_url = steam_reviews_request_url(
        123456, "english", "positive", protocol="web_api_v1"
    )
    for selected, accepted, rejected in (
        (original, legacy_url, new_url),
        (new_scope(), new_url, legacy_url),
    ):
        assert request_boundary(
            "steam_reviews", selected, httpx.Request("GET", accepted)
        ) == ("english_positive", 524288)
        with pytest.raises(JointStop):
            request_boundary("steam_reviews", selected, httpx.Request("GET", rejected))


@pytest.mark.parametrize("language", ("english", "schinese"))
@pytest.mark.parametrize("polarity", ("positive", "negative"))
def test_exact_new_request_and_bound_guard(
    language: SteamReviewLanguage, polarity: SteamReviewPolarity
) -> None:
    url = steam_reviews_request_url(123456, language, polarity, protocol="web_api_v1")
    request = httpx.Request("GET", url)
    assert request.url.host == "api.steampowered.com"
    assert request.url.path == "/IUserReviewsService/GetAppReviews/v1/"
    assert list(request.url.params) == ["input_json"]
    assert json.loads(request.url.params["input_json"]) == {
        "appid": 123456,
        "filter": 1,
        "languages": [language],
        "cursor": "*",
        "review_type": 1 if polarity == "positive" else 2,
        "purchase_type": 1,
        "num_per_page": 20,
    }
    assert request_boundary("steam_reviews", new_scope(), request) == (
        f"{language}_{polarity}",
        524288,
    )


@pytest.mark.parametrize(
    "change",
    [
        "wrong_app",
        "boolean_app",
        "multi_language",
        "all_language",
        "boolean_filter",
        "next_page",
        "extra_filter",
        "extra_key",
        "duplicate_json",
        "duplicate_query",
        "body",
        "wrong_host",
        "old_path",
        "wrong_method",
    ],
)
def test_rejected_new_request_consumes_no_permit_or_dispatch(change: str) -> None:
    selected = new_scope()
    good_url = steam_reviews_request_url(
        123456, "english", "positive", protocol="web_api_v1"
    )
    fields = json.loads(httpx.URL(good_url).params["input_json"])
    field_changes: dict[str, dict[str, object]] = {
        "wrong_app": {"appid": 999},
        "boolean_app": {"appid": True},
        "multi_language": {"languages": ["english", "schinese"]},
        "all_language": {"languages": ["all"]},
        "boolean_filter": {"filter": True},
        "next_page": {"cursor": "next"},
        "extra_filter": {"playtime_min_hours": 2},
    }
    fields.update(field_changes.get(change, {}))
    encoded = json.dumps(fields, separators=(",", ":"))
    if change == "duplicate_json":
        encoded = '{"appid":999,' + encoded[1:]
    params = [("input_json", encoded)]
    if change == "extra_key":
        params.append(("key", "synthetic-not-a-key"))
    if change == "duplicate_query":
        params.append(("input_json", encoded))
    url = STEAM_REVIEWS_WEB_API
    if change == "wrong_host":
        url = "https://example.invalid/IUserReviewsService/GetAppReviews/v1/"
    elif change == "old_path":
        url = "https://store.steampowered.com/appreviews/123456"
    request = httpx.Request(
        "POST" if change == "wrong_method" else "GET",
        url,
        params=tuple(params),
        content=b"unexpected" if change == "body" else b"",
    )
    admission = SyntheticAdmission(selected)
    calls: list[httpx.Request] = []

    async def forbidden(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        pytest.fail("Rejected request reached provider transport.")

    async def exercise() -> None:
        transport = JointSourceTransport(
            admission,
            JointRun(OWNER, RUN, MANIFEST, selected.sha256),
            GRANT,
            "steam_reviews",
            selected,
            asyncio.Lock(),
            execution=JointExecution(NOW + timedelta(seconds=240), lambda: NOW),
            transport=httpx.MockTransport(forbidden),
            clock=lambda: NOW,
        )
        try:
            with pytest.raises(JointStop):
                await transport.handle_async_request(request)
            assert transport.receipt.dispatches == 0
        finally:
            await transport.close_owned()

    asyncio.run(exercise())
    assert admission.occupations == [] and calls == []


@pytest.mark.parametrize("wrapped", [False, True])
def test_new_response_keeps_private_projection_limits(wrapped: bool) -> None:
    message: dict[str, object] = {
        "reviews": [_item(_lawful_text("english", n)) for n in range(20)],
        "query_summary": {"num_reviews": 20},
        "cursor": "unused",
    }
    result = project_steam_user_review_response(
        response_for({"response": message} if wrapped else message),
        steam_app_id=123456,
        language="english",
        polarity="positive",
        retrieved_at=NOW,
    )
    assert result.counts.received_count == 20
    assert result.counts.projected_count == 4
    saved = result.canonical_content_text()
    assert "76561198000000000" not in saved and "private-provider-id" not in saved
    assert "author" not in saved
    assert result.endpoint == STEAM_REVIEWS_WEB_API + "?appid=123456"
    assert result.request_url.startswith(STEAM_REVIEWS_WEB_API + "?input_json=")


@pytest.mark.parametrize(
    "payload",
    [
        {"response": [], "reviews": []},
        {"response": {"reviews": []}, "reviews": []},
        {"success": 1, "reviews": []},
        {"response": {"success": 1, "reviews": []}},
        {"reviews": {}, "query_summary": {"num_reviews": 0}},
        {"reviews": [], "query_summary": {"num_reviews": True}},
        {"reviews": [], "query_summary": {"num_reviews": 1}},
        {"reviews": [_item(_lawful_text("english", n)) for n in range(21)]},
    ],
)
def test_new_response_rejects_ambiguous_or_invalid_content(payload: object) -> None:
    with pytest.raises(SteamUserReviewExpectedFailure):
        project(response_for(payload))


def test_protocol_does_not_disable_duplicate_key_http_or_disclosure_checks() -> None:
    raw = b'{"reviews":[],"reviews":[]}'
    with pytest.raises(SteamUserReviewExpectedFailure):
        project(replace(response_for({}), body=raw, content_length=str(len(raw))))
    with pytest.raises(SteamUserReviewExpectedFailure):
        project(response_for({"reviews": []}, status=429))
    item = _item(_lawful_text("english", 0))
    del item["received_for_free"]
    with pytest.raises(SteamUserReviewExpectedFailure):
        project(response_for({"reviews": [item]}))
    # Absence is not silently reinterpreted as a supplier's false value.
    with pytest.raises(SteamUserReviewExpectedFailure):
        project(replace(response_for({"reviews": []}), protocol="store_v1"))


@pytest.mark.parametrize("failure", ["none", "negative_timeout", "negative_429"])
def test_language_pair_isolation_and_no_legacy_fallback(failure: str) -> None:
    fixture = JointFixtures()
    seen: list[httpx.Request] = []

    async def wire(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        fields = json.loads(request.url.params["input_json"])
        if fields["languages"] == ["english"] and fields["review_type"] == 2:
            if failure == "negative_timeout":
                raise httpx.ReadTimeout("Synthetic timeout.")
            if failure == "negative_429":
                return httpx.Response(429)
        return await fixture.store.wire(request)

    async def collect() -> SteamUserReviewsCollection:
        return await SteamUserReviewsService(
            HttpxSteamUserReviewsTransport(
                transport=httpx.MockTransport(wire), protocol="web_api_v1"
            )
        ).collect(123456)

    result = asyncio.run(collect())
    assert isinstance(result, SteamUserReviewsCollection)
    assert len(seen) == 4
    assert all(r.url.host == "api.steampowered.com" for r in seen)
    assert all(
        "authorization" not in r.headers and "cookie" not in r.headers for r in seen
    )
    assert len(result.collected_strata) == (4 if failure == "none" else 2)
    assert result.language_pairs[-1].status == "collected"
    assert result.language_pairs[0].status == (
        "collected" if failure == "none" else "source_unavailable"
    )


@pytest.mark.parametrize("failed", ["none", "steam_store", "steam_reviews", "all"])
def test_new_protocol_joint_report_survivor_and_insufficiency(
    monkeypatch: pytest.MonkeyPatch, failed: str
) -> None:
    fixture = JointFixtures()
    streams: tuple[Stream, ...] = ("steam_store", "steam_reviews")
    for stream in streams:
        if failed in (stream, "all"):
            fixture.failures[stream] = 503
    monkeypatch.setattr(matrix, "scope", new_scope)
    result, admission, model = matrix.run_fixture(
        fixture, requested=("steam_store", "steam_reviews")
    )
    assert admission.actions[-1] == "close"
    if failed == "all":
        assert isinstance(result, JointInsufficientResult)
        assert model.calls == []
        return
    assert isinstance(result, JointReportExport)
    expected = {"steam_store", "steam_reviews"} - {failed}
    assert {s.stream for s in result.report.source_records} == expected
    assert len(model.calls) == 2
    saved = result.model_dump_json()
    reopened = JointReportExport.model_validate_json(saved, strict=True)
    assert reopened.model_dump_json() == saved
    review_keys = {
        "english_positive",
        "english_negative",
        "schinese_positive",
        "schinese_negative",
    }
    assert sum(key in review_keys for key in admission.occupations) <= 4


def test_shared_api_host_fixture_routes_news_and_reviews_independently() -> None:
    seen: list[str] = []

    class Fixture:
        def transport(self, provider: str) -> httpx.AsyncBaseTransport:
            seen.append(provider)
            return httpx.MockTransport(lambda _: httpx.Response(200, json={}))

    async def exercise() -> None:
        with source_transports(Fixture()):
            async with httpx.AsyncClient(trust_env=False) as client:
                await client.get(STEAM_REVIEWS_WEB_API)
                await client.get(
                    "https://api.steampowered.com/ISteamNews/GetNewsForApp/v2/"
                )
                with pytest.raises(AssertionError, match="Unrequested fixture host"):
                    await client.get("https://api.steampowered.com/unknown")

    asyncio.run(exercise())
    assert seen == ["steam_reviews", "steam_news"]
