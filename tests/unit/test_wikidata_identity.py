from __future__ import annotations

import asyncio
import json
from typing import Any

import pytest
from pydantic import ValidationError

from game_market_intel.identity.wikidata import (
    WikidataIdentityService,
    WikidataIdentityServiceError,
)
from game_market_intel.identity.wikidata_models import WikidataIdentityResolveRequest
from game_market_intel.identity.wikidata_transport import (
    HttpxWikidataIdentityClient,
    WikidataHttpResponse,
    WikidataTransportTimeoutError,
)


def _response(
    payload: Any,
    status_code: int = 200,
    *,
    content_type: str | None = "application/json",
    retry_after_present: bool = False,
) -> WikidataHttpResponse:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    return WikidataHttpResponse(
        status_code=status_code,
        content_type=content_type,
        content_length=str(len(body)),
        retry_after_present=retry_after_present,
        body=body,
    )


def _item_value(qid: str) -> dict[str, Any]:
    return {
        "type": "wikibase-entityid",
        "value": {
            "entity-type": "item",
            "id": qid,
            "numeric-id": int(qid[1:]),
        },
    }


def _statement(datavalue: dict[str, Any], rank: str = "normal") -> dict[str, Any]:
    return {
        "rank": rank,
        "mainsnak": {"snaktype": "value", "datavalue": datavalue},
    }


def _item_claim(qid: str, rank: str = "normal") -> dict[str, Any]:
    return _statement(_item_value(qid), rank)


def _string_claim(value: str, rank: str = "normal") -> dict[str, Any]:
    return _statement({"type": "string", "value": value}, rank)


def _time_claim(
    value: str,
    precision: int,
    *,
    calendar: str = "http://www.wikidata.org/entity/Q1985727",
) -> dict[str, Any]:
    return _statement(
        {
            "type": "time",
            "value": {
                "time": value,
                "precision": precision,
                "calendarmodel": calendar,
            },
        }
    )


def _entity(
    qid: str,
    title: str,
    class_qid: str = "Q7889",
    *,
    aliases: list[str] | None = None,
    extra_claims: dict[str, list[dict[str, Any]]] | None = None,
) -> dict[str, Any]:
    claims = {"P31": [_item_claim(class_qid)]}
    claims.update(extra_claims or {})
    return {
        "id": qid,
        "type": "item",
        "labels": {"en": {"language": "en", "value": title}},
        "descriptions": {"en": {"language": "en", "value": f"Description for {title}"}},
        "aliases": {
            "en": [{"language": "en", "value": alias} for alias in (aliases or [])]
        },
        "claims": claims,
    }


class FakeClient:
    def __init__(
        self,
        search: WikidataHttpResponse,
        entities: WikidataHttpResponse | None = None,
        related: WikidataHttpResponse | None = None,
    ) -> None:
        self.search = search
        self.entities = entities
        self.related = related
        self.calls: list[tuple[str, Any, str, float]] = []

    async def search_entities(
        self, game_name: str, language: str, *, timeout_seconds: float
    ) -> WikidataHttpResponse:
        self.calls.append(("search", game_name, language, timeout_seconds))
        return self.search

    async def get_entities(
        self, qids: tuple[str, ...], language: str, *, timeout_seconds: float
    ) -> WikidataHttpResponse:
        self.calls.append(("entities", qids, language, timeout_seconds))
        assert self.entities is not None
        return self.entities

    async def get_related_labels(
        self, qids: tuple[str, ...], language: str, *, timeout_seconds: float
    ) -> WikidataHttpResponse:
        self.calls.append(("related", qids, language, timeout_seconds))
        assert self.related is not None
        return self.related


def _resolve(
    client: FakeClient,
    *,
    game_name: str = "Synthetic Quest",
    language: str = "en",
):
    request = WikidataIdentityResolveRequest(
        game_name=game_name,
        language=language,
    )
    return asyncio.run(WikidataIdentityService(client).resolve(request))


def test_request_is_strict_normalized_and_language_is_canonical() -> None:
    request = WikidataIdentityResolveRequest(
        game_name="  Cafe\N{COMBINING ACUTE ACCENT} Quest  ",
        language="zh-hans-cn",
    )

    assert request.game_name == "Caf\N{LATIN SMALL LETTER E WITH ACUTE} Quest"
    assert request.language == "zh-Hans-CN"
    with pytest.raises(ValidationError):
        WikidataIdentityResolveRequest(game_name="Quest", language="en", extra=True)
    with pytest.raises(ValidationError):
        WikidataIdentityResolveRequest(game_name="Quest\n", language="en")


def test_happy_path_projects_only_bounded_display_fields_in_three_serial_calls() -> (
    None
):
    client = FakeClient(
        _response({"search": [{"id": "Q100"}, {"id": "Q101"}]}),
        _response(
            {
                "entities": {
                    "Q100": _entity(
                        "Q100",
                        "Synthetic Quest",
                        aliases=["Quest Synthetic"],
                        extra_claims={
                            "P178": [_item_claim("Q900")],
                            "P123": [_item_claim("Q901")],
                            "P400": [_item_claim("Q902")],
                            "P577": [_time_claim("+2026-07-31T00:00:00Z", 11)],
                            "P856": [_string_claim("https://example.invalid/game")],
                            "P1733": [_string_claim("123456")],
                        },
                    ),
                    "Q101": _entity(
                        "Q101",
                        "Synthetic Quest DLC",
                        "Q1066707",
                    ),
                }
            }
        ),
        _response(
            {
                "entities": {
                    "Q900": {
                        "id": "Q900",
                        "labels": {
                            "en": {"language": "en", "value": "Synthetic Studio"}
                        },
                    },
                    "Q901": {
                        "id": "Q901",
                        "labels": {
                            "en": {"language": "en", "value": "Synthetic Publisher"}
                        },
                    },
                    "Q902": {
                        "id": "Q902",
                        "labels": {
                            "en": {"language": "en", "value": "Synthetic Platform"}
                        },
                    },
                }
            }
        ),
    )

    result = _resolve(client)

    assert [call[0] for call in client.calls] == ["search", "entities", "related"]
    assert [call[2] for call in client.calls] == ["en", "en", "en"]
    assert [candidate.wikidata_id for candidate in result.data.candidates] == [
        "Q100",
        "Q101",
    ]
    candidate = result.data.candidates[0]
    assert candidate.canonical_title == "Synthetic Quest"
    assert candidate.alternative_titles == ("Quest Synthetic",)
    assert candidate.entity_class == "video_game"
    assert candidate.developer_names == ("Synthetic Studio",)
    assert candidate.publisher_names == ("Synthetic Publisher",)
    assert candidate.platforms == ("Synthetic Platform",)
    assert candidate.publication_dates == ("2026-07-31",)
    assert candidate.official_website == "https://example.invalid/game"
    assert candidate.steam_app_ids == ("123456",)
    assert candidate.requires_confirmation is True
    assert candidate.identity_provenance.entity_url == (
        "https://www.wikidata.org/wiki/Q100"
    )
    assert result.data.attribution.license == "CC0"
    assert result.warnings == ()


def test_exact_alias_match_precedes_original_search_ordinal() -> None:
    client = FakeClient(
        _response({"search": [{"id": "Q10"}, {"id": "Q11"}]}),
        _response(
            {
                "entities": {
                    "Q10": _entity("Q10", "Other Title"),
                    "Q11": _entity(
                        "Q11", "Canonical Elsewhere", aliases=["Synthetic Quest"]
                    ),
                }
            }
        ),
    )

    result = _resolve(client)

    assert [candidate.wikidata_id for candidate in result.data.candidates] == [
        "Q11",
        "Q10",
    ]


def test_series_and_malformed_candidate_are_omitted_with_count_only_warning() -> None:
    malformed = _entity("Q30", "Private Malformed Q30")
    malformed["claims"]["P1733"] = [_string_claim("not-an-app-id")]
    client = FakeClient(
        _response({"search": [{"id": "Q20"}, {"id": "Q30"}]}),
        _response(
            {
                "entities": {
                    "Q20": _entity("Q20", "Private Series Q20", "Q7058673"),
                    "Q30": malformed,
                }
            }
        ),
    )

    result = _resolve(client)

    assert result.data.candidates == ()
    assert [warning.category for warning in result.warnings] == [
        "identity_no_matches",
        "identity_partial",
    ]
    warning_text = " ".join(warning.message for warning in result.warnings)
    assert "2" in warning_text
    assert "Q20" not in warning_text
    assert "Q30" not in warning_text
    assert "Private" not in warning_text


def test_empty_search_stops_after_one_call() -> None:
    client = FakeClient(_response({"search": []}))

    result = _resolve(client)

    assert result.data.candidates == ()
    assert [warning.category for warning in result.warnings] == ["identity_no_matches"]
    assert [call[0] for call in client.calls] == ["search"]


@pytest.mark.parametrize(
    ("response", "category", "status_code"),
    [
        (_response({}, 429), "identity_rate_limited", 429),
        (_response({}, 503, retry_after_present=True), "identity_rate_limited", 429),
        (_response({}, 500), "identity_upstream", 503),
        (_response({}, content_type="text/html"), "identity_response_invalid", 502),
        (_response({"error": {"code": "maxlag"}}), "identity_rate_limited", 429),
    ],
)
def test_safe_error_categories_are_deterministic(
    response: WikidataHttpResponse,
    category: str,
    status_code: int,
) -> None:
    client = FakeClient(response)

    with pytest.raises(WikidataIdentityServiceError) as captured:
        _resolve(client)

    assert captured.value.category == category
    assert captured.value.status_code == status_code
    assert [call[0] for call in client.calls] == ["search"]


def test_transport_timeout_is_safe_and_never_retried() -> None:
    class TimeoutClient(FakeClient):
        async def search_entities(
            self, game_name: str, language: str, *, timeout_seconds: float
        ) -> WikidataHttpResponse:
            self.calls.append(("search", game_name, language, timeout_seconds))
            raise WikidataTransportTimeoutError

    client = TimeoutClient(_response({"search": []}))

    with pytest.raises(WikidataIdentityServiceError) as captured:
        _resolve(client)

    assert captured.value.category == "identity_timeout"
    assert len(client.calls) == 1


def test_one_active_lookup_guard_is_independent_and_released() -> None:
    class BlockingClient(FakeClient):
        def __init__(self) -> None:
            super().__init__(_response({"search": []}))
            self.entered = asyncio.Event()
            self.release = asyncio.Event()

        async def search_entities(
            self, game_name: str, language: str, *, timeout_seconds: float
        ) -> WikidataHttpResponse:
            self.calls.append(("search", game_name, language, timeout_seconds))
            self.entered.set()
            await self.release.wait()
            return self.search

    async def scenario() -> None:
        client = BlockingClient()
        service = WikidataIdentityService(client)
        request = WikidataIdentityResolveRequest(game_name="Synthetic Quest")
        first = asyncio.create_task(service.resolve(request))
        await client.entered.wait()
        with pytest.raises(WikidataIdentityServiceError) as captured:
            await service.resolve(request)
        assert captured.value.category == "identity_busy"
        client.release.set()
        await first
        await service.resolve(request)

    asyncio.run(scenario())


def test_frozen_transport_parameters_have_exact_order_and_language_fallback() -> None:
    class CapturingClient(HttpxWikidataIdentityClient):
        def __init__(self) -> None:
            self.captured: list[tuple[str, tuple[tuple[str, str], ...], float]] = []

        async def _request(
            self,
            stage: Any,
            params: tuple[tuple[str, str], ...],
            *,
            timeout_seconds: float,
        ) -> WikidataHttpResponse:
            self.captured.append((stage, params, timeout_seconds))
            return _response({})

    async def scenario() -> CapturingClient:
        client = CapturingClient()
        await client.search_entities("Synthetic Quest", "fr", timeout_seconds=5.0)
        await client.get_entities(("Q1", "Q2"), "fr", timeout_seconds=7.0)
        await client.get_related_labels(("Q3",), "en", timeout_seconds=4.0)
        return client

    client = asyncio.run(scenario())

    assert client.captured == [
        (
            "search",
            (
                ("action", "wbsearchentities"),
                ("format", "json"),
                ("formatversion", "2"),
                ("search", "Synthetic Quest"),
                ("language", "fr"),
                ("uselang", "fr"),
                ("type", "item"),
                ("limit", "10"),
                ("maxlag", "5"),
            ),
            5.0,
        ),
        (
            "entities",
            (
                ("action", "wbgetentities"),
                ("format", "json"),
                ("formatversion", "2"),
                ("ids", "Q1|Q2"),
                ("props", "labels|descriptions|aliases|claims"),
                ("languages", "fr|en"),
                ("languagefallback", "1"),
                ("maxlag", "5"),
            ),
            7.0,
        ),
        (
            "related_labels",
            (
                ("action", "wbgetentities"),
                ("format", "json"),
                ("formatversion", "2"),
                ("ids", "Q3"),
                ("props", "labels"),
                ("languages", "en"),
                ("languagefallback", "1"),
                ("maxlag", "5"),
            ),
            4.0,
        ),
    ]
