from __future__ import annotations

import asyncio
import json
from typing import Any

import pytest
from pydantic import ValidationError

from game_market_intel.identity.wikidata import (
    WikidataIdentityService,
    WikidataIdentityServiceError,
    WikidataIdentityServiceResult,
)
from game_market_intel.identity.wikidata_models import WikidataIdentityResolveRequest
from game_market_intel.identity.wikidata_transport import (
    HttpxWikidataIdentityClient,
    WikidataHttpResponse,
    WikidataTransportResponseInvalidError,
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


class FakeClient:
    def __init__(
        self,
        search: WikidataHttpResponse,
        match_enrichment: WikidataHttpResponse | None = None,
    ) -> None:
        self.search = search
        self.match_enrichment = match_enrichment
        self.calls: list[tuple[str, Any, str, float]] = []

    async def search_entities(
        self, game_name: str, language: str, *, timeout_seconds: float
    ) -> WikidataHttpResponse:
        self.calls.append(("search", game_name, language, timeout_seconds))
        return self.search

    async def get_match_entities(
        self,
        qids: tuple[str, ...],
        language: str,
        *,
        timeout_seconds: float,
    ) -> WikidataHttpResponse:
        self.calls.append(("match_enrichment", qids, language, timeout_seconds))
        assert self.match_enrichment is not None
        return self.match_enrichment


def _resolve(
    client: FakeClient,
    *,
    game_name: str = "Synthetic Quest",
    language: str = "en",
) -> WikidataIdentityServiceResult:
    request = WikidataIdentityResolveRequest(
        game_name=game_name,
        language=language,
    )
    return asyncio.run(WikidataIdentityService(client).resolve(request))


def _resolve_for_matching(
    client: FakeClient,
    *,
    game_name: str = "Synthetic Quest",
    language: str = "en",
) -> WikidataIdentityServiceResult:
    request = WikidataIdentityResolveRequest(
        game_name=game_name,
        language=language,
    )
    return asyncio.run(WikidataIdentityService(client).resolve_for_matching(request))


def _statement(
    property_id: str, datatype: str, datavalue: dict[str, Any]
) -> dict[str, Any]:
    return {
        "type": "statement",
        "rank": "normal",
        "mainsnak": {
            "snaktype": "value",
            "property": property_id,
            "datatype": datatype,
            "datavalue": datavalue,
        },
    }


def _match_entity(qid: str, *, igdb_game_id: str = "1942") -> dict[str, Any]:
    return {
        "type": "item",
        "id": qid,
        "labels": {
            "zh-Hans": {"language": "zh-Hans", "value": "合成任务 重制版"},
            "en": {"language": "en", "value": "Synthetic Quest"},
        },
        "aliases": {
            "zh-Hans": [{"language": "zh-Hans", "value": "合成任务"}],
            "en": [{"language": "en", "value": "Synthetic Quest Remake"}],
        },
        "claims": {
            "P31": [
                _statement(
                    "P31",
                    "wikibase-item",
                    {
                        "type": "wikibase-entityid",
                        "value": {
                            "entity-type": "item",
                            "numeric-id": 7889,
                            "id": "Q7889",
                        },
                    },
                )
            ],
            "P577": [
                _statement(
                    "P577",
                    "time",
                    {
                        "type": "time",
                        "value": {
                            "time": "+2023-03-24T00:00:00Z",
                            "timezone": 0,
                            "before": 0,
                            "after": 0,
                            "precision": 11,
                            "calendarmodel": (
                                "http://www.wikidata.org/entity/Q1985727"
                            ),
                        },
                    },
                )
            ],
            "P5794": [
                _statement(
                    "P5794",
                    "external-id",
                    {"type": "string", "value": igdb_game_id},
                )
            ],
        },
    }


def test_request_is_strict_normalized_and_language_is_canonical() -> None:
    request = WikidataIdentityResolveRequest(
        game_name="  Cafe\N{COMBINING ACUTE ACCENT} Quest  ",
        language="zh-hans-cn",
    )

    assert request.game_name == "Caf\N{LATIN SMALL LETTER E WITH ACUTE} Quest"
    assert request.language == "zh-Hans-CN"
    with pytest.raises(ValidationError):
        WikidataIdentityResolveRequest.model_validate(
            {"game_name": "Quest", "language": "en", "extra": True}
        )
    with pytest.raises(ValidationError):
        WikidataIdentityResolveRequest(game_name="Quest\n", language="en")


def test_happy_path_projects_lightweight_rows_in_one_call_without_reordering() -> None:
    client = FakeClient(
        _response(
            {
                "search": [
                    {
                        "id": "Q101",
                        "label": "Synthetic Quest DLC",
                        "description": "First upstream row",
                    },
                    {
                        "id": "Q100",
                        "label": "Synthetic Quest",
                        "description": "Second upstream row",
                    },
                ]
            }
        )
    )

    result = _resolve(client, language="zh-Hans-CN")

    assert [call[0] for call in client.calls] == ["search"]
    assert client.calls[0][2] == "zh-hans-cn"
    assert [candidate.wikidata_id for candidate in result.data.candidates] == [
        "Q101",
        "Q100",
    ]
    candidate = result.data.candidates[0]
    assert candidate.display_title == "Synthetic Quest DLC"
    assert candidate.description == "First upstream row"
    assert set(candidate.model_dump()) == {
        "candidate_id",
        "source",
        "wikidata_id",
        "display_title",
        "description",
        "identity_provenance",
        "requires_confirmation",
    }
    assert candidate.requires_confirmation is True
    assert candidate.identity_provenance.entity_url == (
        "https://www.wikidata.org/wiki/Q101"
    )
    assert result.data.requested_language == "zh-Hans-CN"
    assert result.data.attribution.license == "CC0"
    assert result.warnings == ()


def test_matching_mode_enriches_at_most_five_candidates_in_one_batch() -> None:
    client = FakeClient(
        _response(
            {
                "search": [
                    {
                        "id": "Q101",
                        "label": "合成任务 重制版",
                        "description": "电子游戏",
                    }
                ]
            }
        ),
        _response({"entities": {"Q101": _match_entity("Q101")}}),
    )

    result = _resolve_for_matching(client, language="zh-Hans")

    assert [call[0] for call in client.calls] == ["search", "match_enrichment"]
    assert client.calls[1][1:3] == (("Q101",), "zh-Hans")
    assert result.warnings == ()
    assert len(result.match_enrichments) == 1
    enrichment = result.match_enrichments[0]
    assert enrichment.wikidata_id == "Q101"
    assert enrichment.titles == (
        "合成任务 重制版",
        "Synthetic Quest",
        "合成任务",
        "Synthetic Quest Remake",
    )
    assert enrichment.first_release_year == 2023
    assert enrichment.entity_class == "video game"
    assert enrichment.is_video_game is True
    assert enrichment.igdb_game_ids == ("1942",)


def test_matching_mode_accepts_wikibase_source_language_fallback_metadata() -> None:
    entity = _match_entity("Q101")
    entity["labels"]["zh-Hans"] = {
        "language": "zh-hans",
        "value": "合成任务 重制版",
        "for-language": "zh-Hans",
        "source-language": "zh",
    }
    client = FakeClient(
        _response(
            {
                "search": [
                    {
                        "id": "Q101",
                        "label": "合成任务 重制版",
                        "description": "电子游戏",
                    }
                ]
            }
        ),
        _response({"entities": {"Q101": entity}}),
    )

    result = _resolve_for_matching(client, language="zh-Hans")

    assert result.warnings == ()
    assert len(result.match_enrichments) == 1
    enrichment = result.match_enrichments[0]
    assert enrichment.first_release_year == 2023
    assert enrichment.entity_class == "video game"
    assert enrichment.is_video_game is True
    assert enrichment.igdb_game_ids == ("1942",)
    assert "合成任务 重制版" in enrichment.titles


def test_matching_mode_rejects_invalid_source_language_and_fails_soft() -> None:
    entity = _match_entity("Q101")
    entity["labels"]["zh-Hans"]["source-language"] = "invalid language"
    client = FakeClient(
        _response(
            {
                "search": [
                    {
                        "id": "Q101",
                        "label": "合成任务 重制版",
                        "description": "电子游戏",
                    }
                ]
            }
        ),
        _response({"entities": {"Q101": entity}}),
    )

    result = _resolve_for_matching(client, language="zh-Hans")

    assert len(result.data.candidates) == 1
    assert result.match_enrichments == ()
    assert [warning.category for warning in result.warnings] == ["identity_partial"]


def test_matching_enrichment_failure_retains_discovery_candidates_safely() -> None:
    class TimeoutEnrichmentClient(FakeClient):
        async def get_match_entities(
            self,
            qids: tuple[str, ...],
            language: str,
            *,
            timeout_seconds: float,
        ) -> WikidataHttpResponse:
            self.calls.append(("match_enrichment", qids, language, timeout_seconds))
            raise WikidataTransportTimeoutError

    client = TimeoutEnrichmentClient(
        _response({"search": [{"id": "Q101", "label": "Synthetic Quest"}]})
    )

    result = _resolve_for_matching(client)

    assert len(result.data.candidates) == 1
    assert result.match_enrichments == ()
    assert [call[0] for call in client.calls] == ["search", "match_enrichment"]
    assert [warning.category for warning in result.warnings] == ["identity_partial"]
    assert "Q101" not in result.warnings[0].message


def test_search_only_client_remains_compatible_and_matching_degrades_safely() -> None:
    class SearchOnlyClient:
        def __init__(self) -> None:
            self.calls = 0

        async def search_entities(
            self, game_name: str, language: str, *, timeout_seconds: float
        ) -> WikidataHttpResponse:
            self.calls += 1
            return _response({"search": [{"id": "Q101", "label": "Synthetic Quest"}]})

    client = SearchOnlyClient()
    request = WikidataIdentityResolveRequest(
        game_name="Synthetic Quest",
        language="en",
    )

    result = asyncio.run(WikidataIdentityService(client).resolve_for_matching(request))

    assert client.calls == 1
    assert len(result.data.candidates) == 1
    assert result.match_enrichments == ()
    assert [warning.category for warning in result.warnings] == ["identity_partial"]


def test_duplicate_qids_keep_first_ordinal_and_candidate_id_is_deterministic() -> None:
    client = FakeClient(
        _response(
            {
                "search": [
                    {"id": "Q10", "label": "First title", "description": "First"},
                    {"id": "Q10", "label": "Later title", "description": "Later"},
                    {"id": "Q11", "label": "Second QID", "description": None},
                ]
            }
        )
    )

    first = _resolve(client)
    second = _resolve(FakeClient(client.search))

    assert [candidate.wikidata_id for candidate in first.data.candidates] == [
        "Q10",
        "Q11",
    ]
    assert first.data.candidates[0].display_title == "First title"
    assert (
        first.data.candidates[0].candidate_id == second.data.candidates[0].candidate_id
    )
    assert first.warnings == ()


def test_malformed_rows_and_description_are_omitted_with_count_only_warning() -> None:
    client = FakeClient(
        _response(
            {
                "search": [
                    {"id": "Q20", "label": "Private Valid Q20", "description": 3},
                    {"id": "bad", "label": "Private Invalid QID"},
                    {"id": "Q30", "label": "Private\nInvalid title"},
                ]
            }
        )
    )

    result = _resolve(client)

    assert [candidate.wikidata_id for candidate in result.data.candidates] == ["Q20"]
    assert result.data.candidates[0].description is None
    assert [warning.category for warning in result.warnings] == ["identity_partial"]
    warning_text = " ".join(warning.message for warning in result.warnings)
    assert "3" in warning_text
    assert "Q20" not in warning_text
    assert "Q30" not in warning_text
    assert "Private" not in warning_text
    assert [call[0] for call in client.calls] == ["search"]


def test_more_than_five_search_rows_fail_closed_after_one_call() -> None:
    client = FakeClient(
        _response(
            {
                "search": [
                    {"id": f"Q{index}", "label": f"Candidate {index}"}
                    for index in range(1, 7)
                ]
            }
        )
    )

    with pytest.raises(WikidataIdentityServiceError) as captured:
        _resolve(client)

    assert captured.value.category == "identity_response_invalid"
    assert captured.value.status_code == 502
    assert [call[0] for call in client.calls] == ["search"]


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


def test_frozen_transport_parameters_cover_search_and_one_match_enrichment() -> None:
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
        await client.get_match_entities(("Q101", "Q102"), "fr", timeout_seconds=8.0)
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
                ("limit", "5"),
                ("maxlag", "5"),
            ),
            5.0,
        ),
        (
            "match_enrichment",
            (
                ("action", "wbgetentities"),
                ("format", "json"),
                ("formatversion", "2"),
                ("ids", "Q101|Q102"),
                ("props", "labels|aliases|claims"),
                ("languages", "fr|en"),
                ("languagefallback", "1"),
                ("uselang", "en"),
                ("maxlag", "5"),
            ),
            8.0,
        ),
    ]


def test_match_enrichment_transport_rejects_unbounded_or_invalid_qids_before_io() -> (
    None
):
    async def scenario() -> None:
        client = HttpxWikidataIdentityClient()
        for qids in (
            (),
            ("Q1", "Q2", "Q3", "Q4", "Q5", "Q6"),
            ("Q1", "Q1"),
            ("bad",),
        ):
            with pytest.raises(WikidataTransportResponseInvalidError):
                await client.get_match_entities(qids, "en", timeout_seconds=8.0)

    asyncio.run(scenario())
