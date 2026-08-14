from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from typing import Any

import httpx
import pytest

from game_market_intel.identity.wikidata import (
    WikidataIdentityService,
    WikidataIdentityServiceError,
    WikidataIdentityServiceResult,
)
from game_market_intel.identity.wikidata_models import (
    MAX_PROJECTED_RESPONSE_BYTES,
    WikidataIdentityResolveRequest,
)
from game_market_intel.identity.wikidata_transport import (
    SEARCH_RESPONSE_BYTES,
    HttpxWikidataIdentityClient,
    WikidataHttpResponse,
    WikidataTransportResponseInvalidError,
)


def _raw_response(
    body: bytes,
    *,
    content_length: str | None = None,
    content_type: str | None = "application/json",
) -> WikidataHttpResponse:
    return WikidataHttpResponse(
        status_code=200,
        content_type=content_type,
        content_length=content_length if content_length is not None else str(len(body)),
        retry_after_present=False,
        body=body,
    )


class _SingleResponseClient:
    def __init__(self, response: WikidataHttpResponse) -> None:
        self.response = response
        self.calls = 0

    async def search_entities(
        self,
        game_name: str,
        language: str,
        *,
        timeout_seconds: float,
    ) -> WikidataHttpResponse:
        self.calls += 1
        return self.response


def _resolve(
    response: WikidataHttpResponse,
) -> tuple[WikidataIdentityServiceResult, _SingleResponseClient]:
    client = _SingleResponseClient(response)
    request = WikidataIdentityResolveRequest(game_name="Synthetic Quest")
    return asyncio.run(WikidataIdentityService(client).resolve(request)), client


def test_first_valid_qid_occurrence_wins_even_when_its_label_is_invalid() -> None:
    response = _raw_response(
        b'{"search":['
        b'{"id":"Q10","label":"Unsafe\\nTitle"},'
        b'{"id":"Q10","label":"Later valid title"}'
        b"]}"
    )

    result, client = _resolve(response)

    assert result.data.candidates == ()
    assert [warning.category for warning in result.warnings] == [
        "identity_no_matches",
        "identity_partial",
    ]
    assert client.calls == 1


def test_unknown_search_keys_and_html_display_are_ignored() -> None:
    response = _raw_response(
        b'{"search":[{"id":"Q20","label":"Plain title",'
        b'"description":"Plain context","display":"<b>unsafe</b>",'
        b'"unknown":{"nested":true}}],"search-continue":5}'
    )

    result, client = _resolve(response)

    assert len(result.data.candidates) == 1
    candidate = result.data.candidates[0]
    assert candidate.display_title == "Plain title"
    assert candidate.description == "Plain context"
    assert "display" not in candidate.model_dump()
    assert "unknown" not in candidate.model_dump()
    assert client.calls == 1


@pytest.mark.parametrize(
    "response",
    [
        _raw_response(b"\xff"),
        _raw_response(b"{"),
        _raw_response(b"[]"),
        _raw_response(b'{"search":{}}'),
        _raw_response(b'{"search":[]}', content_length="invalid"),
        _raw_response(b'{"search":[]}', content_length=str(SEARCH_RESPONSE_BYTES + 1)),
        _raw_response(b"x" * (SEARCH_RESPONSE_BYTES + 1)),
    ],
)
def test_invalid_utf8_json_schema_and_byte_bounds_fail_closed(
    response: WikidataHttpResponse,
) -> None:
    client = _SingleResponseClient(response)

    with pytest.raises(WikidataIdentityServiceError) as captured:
        asyncio.run(
            WikidataIdentityService(client).resolve(
                WikidataIdentityResolveRequest(game_name="Synthetic Quest")
            )
        )

    assert captured.value.category == "identity_response_invalid"
    assert captured.value.status_code == 502
    assert client.calls == 1


def test_cancellation_releases_the_independent_active_guard() -> None:
    class CancelThenCompleteClient(_SingleResponseClient):
        def __init__(self) -> None:
            super().__init__(_raw_response(b'{"search":[]}'))
            self.entered = asyncio.Event()

        async def search_entities(
            self,
            game_name: str,
            language: str,
            *,
            timeout_seconds: float,
        ) -> WikidataHttpResponse:
            self.calls += 1
            if self.calls == 1:
                self.entered.set()
                await asyncio.Event().wait()
            return self.response

    async def scenario() -> None:
        client = CancelThenCompleteClient()
        service = WikidataIdentityService(client)
        request = WikidataIdentityResolveRequest(game_name="Synthetic Quest")
        first = asyncio.create_task(service.resolve(request))
        await client.entered.wait()
        first.cancel()
        with pytest.raises(asyncio.CancelledError):
            await first
        result = await service.resolve(request)
        assert result.data.candidates == ()
        assert client.calls == 2

    asyncio.run(scenario())


def test_transport_uses_only_the_frozen_get_headers_and_client_isolation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, Any] = {}

    class FakeResponse:
        status_code = 200
        headers = {
            "Content-Type": "application/json",
            "Content-Length": "13",
        }

        async def aiter_bytes(self) -> AsyncIterator[bytes]:
            yield b'{"search":[]}'

    class FakeStreamContext:
        async def __aenter__(self) -> FakeResponse:
            return FakeResponse()

        async def __aexit__(self, *args: object) -> None:
            return None

    class FakeAsyncClient:
        def __init__(self, **kwargs: Any) -> None:
            captured["client"] = kwargs

        async def __aenter__(self) -> FakeAsyncClient:
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

        def stream(self, method: str, url: str, **kwargs: Any) -> FakeStreamContext:
            captured["stream"] = (method, url, kwargs)
            return FakeStreamContext()

    monkeypatch.setattr(httpx, "AsyncClient", FakeAsyncClient)

    response = asyncio.run(
        HttpxWikidataIdentityClient().search_entities(
            "Synthetic Quest",
            "en",
            timeout_seconds=5.0,
        )
    )

    client_kwargs = captured["client"]
    assert client_kwargs["auth"] is None
    assert client_kwargs["cookies"] == {}
    assert client_kwargs["follow_redirects"] is False
    assert client_kwargs["trust_env"] is False
    assert isinstance(client_kwargs["timeout"], httpx.Timeout)
    method, url, stream_kwargs = captured["stream"]
    assert method == "GET"
    assert url == "https://www.wikidata.org/w/api.php"
    assert stream_kwargs["headers"] == {
        "Accept": "application/json",
        "Accept-Encoding": "gzip",
        "User-Agent": (
            "GameMarketIntelligenceAgent-Wikidata/0.1 "
            "(https://github.com/Josh-Gamer/game-market-intelligence-agent)"
        ),
    }
    assert stream_kwargs["params"][-2:] == (("limit", "5"), ("maxlag", "5"))
    assert response.body == b'{"search":[]}'


def test_transport_streaming_cap_stops_without_retry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured = {"streams": 0}

    class FakeResponse:
        status_code = 200
        headers = {"Content-Type": "application/json"}

        async def aiter_bytes(self) -> AsyncIterator[bytes]:
            yield b"x" * SEARCH_RESPONSE_BYTES
            yield b"x"

    class FakeStreamContext:
        async def __aenter__(self) -> FakeResponse:
            return FakeResponse()

        async def __aexit__(self, *args: object) -> None:
            return None

    class FakeAsyncClient:
        def __init__(self, **kwargs: Any) -> None:
            pass

        async def __aenter__(self) -> FakeAsyncClient:
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

        def stream(self, *args: Any, **kwargs: Any) -> FakeStreamContext:
            captured["streams"] += 1
            return FakeStreamContext()

    monkeypatch.setattr(httpx, "AsyncClient", FakeAsyncClient)

    with pytest.raises(WikidataTransportResponseInvalidError):
        asyncio.run(
            HttpxWikidataIdentityClient().search_entities(
                "Synthetic Quest",
                "en",
                timeout_seconds=5.0,
            )
        )

    assert captured["streams"] == 1


def test_active_transport_contract_has_no_entity_or_related_label_stage() -> None:
    assert SEARCH_RESPONSE_BYTES == 131_072
    assert MAX_PROJECTED_RESPONSE_BYTES == 196_608
    assert not hasattr(HttpxWikidataIdentityClient, "get_entities")
    assert not hasattr(HttpxWikidataIdentityClient, "get_related_labels")
