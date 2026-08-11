from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest

from game_market_intel.sources.wikidata_game_profile import (
    WIKIDATA_GAME_PROFILE_CONTENT_BYTES,
    WIKIDATA_GAME_PROFILE_RESPONSE_BYTES,
    HttpxWikidataGameProfileClient,
    WikidataGameProfileHttpResponse,
    WikidataGameProfileProjectionError,
    WikidataGameProfileSourceError,
    WikidataGameProfileSourceService,
    WikidataGameProfileTransportResponseInvalidError,
    project_wikidata_game_profile,
)

_NOW = datetime(2026, 8, 11, 0, 0, tzinfo=UTC)


def _item(qid: str) -> dict[str, object]:
    return {
        "type": "wikibase-entityid",
        "value": {
            "entity-type": "item",
            "numeric-id": int(qid[1:]),
            "id": qid,
        },
    }


def _statement(
    property_id: str,
    datatype: str,
    datavalue: object | None,
    *,
    rank: str = "normal",
    snaktype: str = "value",
    qualified: bool = False,
) -> dict[str, object]:
    mainsnak: dict[str, object] = {
        "snaktype": snaktype,
        "property": property_id,
        "datatype": datatype,
    }
    if datavalue is not None:
        mainsnak["datavalue"] = datavalue
    statement: dict[str, object] = {
        "type": "statement",
        "rank": rank,
        "mainsnak": mainsnak,
    }
    if qualified:
        statement["qualifiers"] = {"P585": []}
        statement["qualifiers-order"] = ["P585"]
        statement["references"] = [{"snaks": {}, "snaks-order": []}]
    return statement


def _entity() -> dict[str, object]:
    return {
        "entities": {
            "Q42": {
                "pageid": 42,
                "ns": 0,
                "title": "Q42",
                "lastrevid": 7,
                "modified": "2026-08-11T00:00:00Z",
                "type": "item",
                "id": "Q42",
                "labels": {
                    "zh": {"language": "zh", "value": "合成任务"},
                    "en": {"language": "en", "value": "Synthetic Quest"},
                },
                "descriptions": {
                    "zh": {"language": "zh", "value": "一款合成冒险游戏"},
                    "en": {"language": "en", "value": "synthetic adventure game"},
                },
                "aliases": {
                    "zh": [{"language": "zh", "value": "合成冒险"}],
                    "en": [{"language": "en", "value": "Synthetic Adventure"}],
                },
                "claims": {
                    "P31": [
                        _statement("P31", "wikibase-item", _item("Q7889")),
                        _statement(
                            "P31", "wikibase-item", _item("Q999"), rank="preferred"
                        ),
                        _statement(
                            "P31", "wikibase-item", _item("Q1"), rank="deprecated"
                        ),
                    ],
                    "P577": [
                        _statement(
                            "P577",
                            "time",
                            {
                                "type": "time",
                                "value": {
                                    "time": "+2024-03-00T00:00:00Z",
                                    "timezone": 0,
                                    "before": 0,
                                    "after": 0,
                                    "precision": 10,
                                    "calendarmodel": "http://www.wikidata.org/entity/Q1985727",
                                },
                            },
                            qualified=True,
                        )
                    ],
                    "P178": [_statement("P178", "wikibase-item", _item("Q100"))],
                    "P123": [_statement("P123", "wikibase-item", _item("Q101"))],
                    "P400": [_statement("P400", "wikibase-item", _item("Q102"))],
                    "P136": [_statement("P136", "wikibase-item", _item("Q103"))],
                    "P179": [_statement("P179", "wikibase-item", _item("Q104"))],
                    "P404": [_statement("P404", "wikibase-item", _item("Q105"))],
                    "P856": [
                        _statement(
                            "P856",
                            "url",
                            {"type": "string", "value": "https://example.test/game"},
                        )
                    ],
                    "P1476": [
                        _statement(
                            "P1476",
                            "monolingualtext",
                            {
                                "type": "monolingualtext",
                                "value": {"text": "Synthetic Quest", "language": "en"},
                            },
                        )
                    ],
                    "P1733": [
                        _statement(
                            "P1733", "external-id", {"type": "string", "value": "123"}
                        )
                    ],
                    "P5794": [
                        _statement(
                            "P5794", "external-id", {"type": "string", "value": "1942"}
                        )
                    ],
                    "P999": {"ignored": "without validation"},
                },
            }
        }
    }


def _response(payload: object, status: int = 200) -> WikidataGameProfileHttpResponse:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    return WikidataGameProfileHttpResponse(
        status,
        "application/json; charset=utf-8",
        str(len(body)),
        False,
        body,
    )


def test_projection_preserves_exact_qid_rank_precision_and_safe_bounds() -> None:
    profile = project_wikidata_game_profile(_entity(), "Q42", "zh", retrieved_at=_NOW)

    projection = profile.structured_projection
    assert profile.title == "合成任务"
    assert profile.title_candidates == (
        "合成任务",
        "合成冒险",
        "Synthetic Adventure",
        "Synthetic Quest",
    )
    assert tuple(value.qid for value in projection.instance_of) == ("Q999",)
    assert projection.publication_dates[0].display == "2024-03"
    assert projection.publication_dates[0].source_time == "+2024-03-00T00:00:00Z"
    assert projection.developers[0].canonical_dict() == {
        "entity_url": "https://www.wikidata.org/wiki/Q100",
        "qid": "Q100",
    }
    assert projection.official_websites == ("https://example.test/game",)
    assert projection.steam_application_ids == ("123",)
    assert projection.igdb_game_ids == ("1942",)
    codes = [event.code for event in profile.limitation_events]
    assert codes == [
        "deprecated_rank_omitted",
        "normal_rank_omitted",
        "qualifiers_references_not_interpreted",
    ]
    assert (
        len(profile.content_text.encode("utf-8")) <= WIKIDATA_GAME_PROFILE_CONTENT_BYTES
    )
    assert "ignored" not in profile.content_text
    assert '"references":' not in profile.content_text


def test_projection_caps_each_allowlisted_property_and_discloses_excess() -> None:
    payload = _entity()
    claims = payload["entities"]["Q42"]["claims"]  # type: ignore[index]
    claims["P400"] = [
        _statement("P400", "wikibase-item", _item(f"Q{1000 + index}"))
        for index in range(13)
    ]
    profile = project_wikidata_game_profile(payload, "Q42", "en", retrieved_at=_NOW)
    assert len(profile.structured_projection.platforms) == 12
    assert any(
        event.code == "property_projected_bound" and event.property_id == "P400"
        for event in profile.limitation_events
    )

    claims["P400"] = [
        _statement("P400", "wikibase-item", _item(f"Q{2000 + index}"))
        for index in range(65)
    ]
    with pytest.raises(WikidataGameProfileProjectionError):
        project_wikidata_game_profile(payload, "Q42", "en", retrieved_at=_NOW)


@pytest.mark.parametrize(
    "mutate",
    [
        lambda entity: entity["entities"].update(
            {"Q43": entity["entities"].pop("Q42")}
        ),
        lambda entity: entity["entities"]["Q42"].update({"type": "property"}),
        lambda entity: entity["entities"]["Q42"].update({"missing": ""}),
        lambda entity: entity["entities"]["Q42"].update({"redirects": {"from": "Q42"}}),
        lambda entity: entity["entities"]["Q42"]["labels"]["en"].update(
            {"value": "<b>unsafe</b>"}
        ),
        lambda entity: entity["entities"]["Q42"]["claims"]["P856"][0]["mainsnak"][
            "datavalue"
        ].update({"value": "https://user:pass@example.test"}),
        lambda entity: entity["entities"]["Q42"]["claims"]["P178"][0][
            "mainsnak"
        ].update({"datatype": "string"}),
    ],
)
def test_projection_fails_closed_for_identity_term_url_and_datatype_drift(
    mutate: Any,
) -> None:
    payload = _entity()
    mutate(payload)
    with pytest.raises(WikidataGameProfileProjectionError):
        project_wikidata_game_profile(payload, "Q42", "en", retrieved_at=_NOW)


class _SingleResponseClient:
    def __init__(self, response: WikidataGameProfileHttpResponse) -> None:
        self.response = response
        self.calls: list[tuple[str, str, float]] = []

    async def get_entity(
        self, qid: str, language: str, *, timeout_seconds: float
    ) -> WikidataGameProfileHttpResponse:
        self.calls.append((qid, language, timeout_seconds))
        return self.response


def test_service_uses_one_request_and_maps_rate_limit_without_retry() -> None:
    success = _SingleResponseClient(_response(_entity()))
    profile = asyncio.run(
        WikidataGameProfileSourceService(success, clock=lambda: _NOW).acquire(
            "Q42", "en"
        )
    )
    assert profile.qid == "Q42"
    assert success.calls == [("Q42", "en", 8.0)]

    rate_limited = _SingleResponseClient(
        WikidataGameProfileHttpResponse(
            200, "application/json", None, False, b'{"error":{"code":"maxlag"}}'
        )
    )
    with pytest.raises(WikidataGameProfileSourceError) as error:
        asyncio.run(WikidataGameProfileSourceService(rate_limited).acquire("Q42", "en"))
    assert error.value.category == "source_rate_limited"
    assert len(rate_limited.calls) == 1


def test_transport_uses_exact_ordered_get_and_isolated_client(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, Any] = {}

    class FakeResponse:
        status_code = 200
        headers = {"Content-Type": "application/json", "Content-Length": "2"}

        async def aiter_bytes(self) -> AsyncIterator[bytes]:
            yield b"{}"

    class FakeStream:
        async def __aenter__(self) -> FakeResponse:
            return FakeResponse()

        async def __aexit__(self, *args: object) -> None:
            return None

    class FakeClient:
        def __init__(self, **kwargs: Any) -> None:
            captured["client"] = kwargs

        async def __aenter__(self) -> FakeClient:
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

        def stream(self, method: str, url: str, **kwargs: Any) -> FakeStream:
            captured["stream"] = (method, url, kwargs)
            return FakeStream()

    monkeypatch.setattr(httpx, "AsyncClient", FakeClient)
    asyncio.run(
        HttpxWikidataGameProfileClient().get_entity("Q42", "zh", timeout_seconds=8.0)
    )
    client = captured["client"]
    assert client["auth"] is None and client["cookies"] == {}
    assert client["follow_redirects"] is False and client["trust_env"] is False
    method, url, kwargs = captured["stream"]
    assert (method, url) == ("GET", "https://www.wikidata.org/w/api.php")
    assert kwargs["params"] == (
        ("action", "wbgetentities"),
        ("format", "json"),
        ("formatversion", "2"),
        ("ids", "Q42"),
        ("props", "labels|descriptions|aliases|claims"),
        ("languages", "zh|en"),
        ("languagefallback", "1"),
        ("uselang", "en"),
        ("maxlag", "5"),
    )


def test_transport_streamed_decompressed_cap_fails_without_retry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = 0

    class FakeResponse:
        status_code = 200
        headers = {"Content-Type": "application/json"}

        async def aiter_bytes(self) -> AsyncIterator[bytes]:
            yield b"x" * WIKIDATA_GAME_PROFILE_RESPONSE_BYTES
            yield b"x"

    class FakeStream:
        async def __aenter__(self) -> FakeResponse:
            return FakeResponse()

        async def __aexit__(self, *args: object) -> None:
            return None

    class FakeClient:
        def __init__(self, **kwargs: Any) -> None:
            pass

        async def __aenter__(self) -> FakeClient:
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

        def stream(self, *args: Any, **kwargs: Any) -> FakeStream:
            nonlocal calls
            calls += 1
            return FakeStream()

    monkeypatch.setattr(httpx, "AsyncClient", FakeClient)
    with pytest.raises(WikidataGameProfileTransportResponseInvalidError):
        asyncio.run(
            HttpxWikidataGameProfileClient().get_entity(
                "Q42", "en", timeout_seconds=8.0
            )
        )
    assert calls == 1
