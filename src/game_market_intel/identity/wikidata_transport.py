"""Fixed, credential-free Wikidata Action API transport."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol

import httpx

WIKIDATA_API_URL = "https://www.wikidata.org/w/api.php"
WIKIDATA_USER_AGENT = (
    "GameMarketIntelligenceAgent-Wikidata/0.1 "
    "(https://github.com/Josh-Gamer/game-market-intelligence-agent)"
)
SEARCH_RESPONSE_BYTES = 131_072
ENTITY_RESPONSE_BYTES = 524_288
RELATED_LABEL_RESPONSE_BYTES = 262_144

WikidataStage = Literal["search", "entities", "related_labels"]


@dataclass(frozen=True)
class WikidataHttpResponse:
    status_code: int
    content_type: str | None
    content_length: str | None
    retry_after_present: bool
    body: bytes


class WikidataTransportTimeoutError(Exception):
    """A bounded Wikidata stage exceeded its deadline."""


class WikidataTransportUpstreamError(Exception):
    """A Wikidata stage failed without a trusted HTTP response."""


class WikidataTransportResponseInvalidError(Exception):
    """A Wikidata response violated its declared or streamed byte cap."""


class WikidataIdentityClient(Protocol):
    async def search_entities(
        self,
        game_name: str,
        language: str,
        *,
        timeout_seconds: float,
    ) -> WikidataHttpResponse: ...

    async def get_entities(
        self,
        qids: tuple[str, ...],
        language: str,
        *,
        timeout_seconds: float,
    ) -> WikidataHttpResponse: ...

    async def get_related_labels(
        self,
        qids: tuple[str, ...],
        language: str,
        *,
        timeout_seconds: float,
    ) -> WikidataHttpResponse: ...


_STAGE_CAPS: dict[WikidataStage, int] = {
    "search": SEARCH_RESPONSE_BYTES,
    "entities": ENTITY_RESPONSE_BYTES,
    "related_labels": RELATED_LABEL_RESPONSE_BYTES,
}
_HEADERS = {
    "Accept": "application/json",
    "Accept-Encoding": "gzip",
    "User-Agent": WIKIDATA_USER_AGENT,
}


def _validate_declared_length(value: str | None, cap: int) -> None:
    if value is None:
        return
    try:
        declared = int(value, 10)
    except ValueError as exc:
        raise WikidataTransportResponseInvalidError from exc
    if declared < 0 or declared > cap:
        raise WikidataTransportResponseInvalidError


def _language_values(language: str) -> str:
    return language if language == "en" else f"{language}|en"


class HttpxWikidataIdentityClient:
    """Production client for only the three frozen serial GET stages."""

    async def _request(
        self,
        stage: WikidataStage,
        params: tuple[tuple[str, str], ...],
        *,
        timeout_seconds: float,
    ) -> WikidataHttpResponse:
        cap = _STAGE_CAPS[stage]
        try:
            async with httpx.AsyncClient(
                auth=None,
                cookies={},
                follow_redirects=False,
                timeout=httpx.Timeout(timeout_seconds),
                trust_env=False,
            ) as client:
                async with client.stream(
                    "GET",
                    WIKIDATA_API_URL,
                    headers=_HEADERS,
                    params=params,
                ) as response:
                    content_type = response.headers.get("Content-Type")
                    content_length = response.headers.get("Content-Length")
                    _validate_declared_length(content_length, cap)
                    chunks: list[bytes] = []
                    received = 0
                    async for chunk in response.aiter_bytes():
                        received += len(chunk)
                        if received > cap:
                            raise WikidataTransportResponseInvalidError
                        chunks.append(chunk)
                    return WikidataHttpResponse(
                        status_code=response.status_code,
                        content_type=content_type,
                        content_length=content_length,
                        retry_after_present="Retry-After" in response.headers,
                        body=b"".join(chunks),
                    )
        except WikidataTransportResponseInvalidError:
            raise
        except httpx.TimeoutException as exc:
            raise WikidataTransportTimeoutError from exc
        except httpx.HTTPError as exc:
            raise WikidataTransportUpstreamError from exc

    async def search_entities(
        self,
        game_name: str,
        language: str,
        *,
        timeout_seconds: float,
    ) -> WikidataHttpResponse:
        return await self._request(
            "search",
            (
                ("action", "wbsearchentities"),
                ("format", "json"),
                ("formatversion", "2"),
                ("search", game_name),
                ("language", language),
                ("uselang", language),
                ("type", "item"),
                ("limit", "10"),
                ("maxlag", "5"),
            ),
            timeout_seconds=timeout_seconds,
        )

    async def get_entities(
        self,
        qids: tuple[str, ...],
        language: str,
        *,
        timeout_seconds: float,
    ) -> WikidataHttpResponse:
        return await self._request(
            "entities",
            (
                ("action", "wbgetentities"),
                ("format", "json"),
                ("formatversion", "2"),
                ("ids", "|".join(qids)),
                ("props", "labels|descriptions|aliases|claims"),
                ("languages", _language_values(language)),
                ("languagefallback", "1"),
                ("maxlag", "5"),
            ),
            timeout_seconds=timeout_seconds,
        )

    async def get_related_labels(
        self,
        qids: tuple[str, ...],
        language: str,
        *,
        timeout_seconds: float,
    ) -> WikidataHttpResponse:
        return await self._request(
            "related_labels",
            (
                ("action", "wbgetentities"),
                ("format", "json"),
                ("formatversion", "2"),
                ("ids", "|".join(qids)),
                ("props", "labels"),
                ("languages", _language_values(language)),
                ("languagefallback", "1"),
                ("maxlag", "5"),
            ),
            timeout_seconds=timeout_seconds,
        )
