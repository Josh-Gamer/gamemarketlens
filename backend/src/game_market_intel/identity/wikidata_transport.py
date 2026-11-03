"""Fixed, credential-free Wikidata Action API transport."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Literal, Protocol, runtime_checkable

import httpx

WIKIDATA_API_URL = "https://www.wikidata.org/w/api.php"
WIKIDATA_USER_AGENT = (
    "GameMarketIntelligenceAgent-Wikidata/0.1 "
    "(https://github.com/Josh-Gamer/game-market-intelligence-agent)"
)
SEARCH_RESPONSE_BYTES = 131_072
MATCH_ENRICHMENT_RESPONSE_BYTES = 1_572_864
MATCH_ENRICHMENT_QID_CAP = 5

WikidataStage = Literal["search", "match_enrichment"]

_QID = re.compile(r"^Q[1-9][0-9]*$")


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


@runtime_checkable
class WikidataMatchEnrichmentClient(Protocol):
    async def get_match_entities(
        self,
        qids: tuple[str, ...],
        language: str,
        *,
        timeout_seconds: float,
    ) -> WikidataHttpResponse: ...


_STAGE_CAPS: dict[WikidataStage, int] = {
    "search": SEARCH_RESPONSE_BYTES,
    "match_enrichment": MATCH_ENRICHMENT_RESPONSE_BYTES,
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


class HttpxWikidataIdentityClient:
    """Production client for search and one optional bounded match enrichment."""

    def __init__(
        self,
        on_request: Callable[[httpx.Request], Awaitable[None]] | None = None,
        *,
        title_search: bool = False,
        interactive: bool = False,
    ) -> None:
        self._on_request = on_request
        self._title_search = title_search
        self._interactive = interactive

    def _lag_parameters(self) -> tuple[tuple[str, str], ...]:
        # Wikimedia permits omission only for a user waiting on an interactive
        # lookup. Background clients retain maxlag=5; this adds no retry.
        return () if getattr(self, "_interactive", False) else (("maxlag", "5"),)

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
                event_hooks=(
                    {"request": [self._on_request]} if self._on_request else None
                ),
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
        if getattr(self, "_title_search", False) and any(
            "CJK UNIFIED IDEOGRAPH" in unicodedata.name(char, "") for char in game_name
        ):
            # Keep the user text inside one literal label/alias phrase. Query
            # operators, language suffixes and wildcards cannot escape it.
            phrase = "".join(
                char if char.isalnum() or char.isspace() else " " for char in game_name
            )
            return await self._request(
                "search",
                (
                    ("action", "query"),
                    ("format", "json"),
                    ("formatversion", "2"),
                    ("list", "search"),
                    ("srsearch", f'inlabel:"{phrase}"'),
                    ("srnamespace", "0"),
                    ("srlimit", "5"),
                    ("srprop", ""),
                    ("srinfo", ""),
                    ("uselang", language),
                    *self._lag_parameters(),
                ),
                timeout_seconds=timeout_seconds,
            )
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
                ("limit", "5"),
                *self._lag_parameters(),
            ),
            timeout_seconds=timeout_seconds,
        )

    async def get_match_entities(
        self,
        qids: tuple[str, ...],
        language: str,
        *,
        timeout_seconds: float,
    ) -> WikidataHttpResponse:
        if (
            not 1 <= len(qids) <= MATCH_ENRICHMENT_QID_CAP
            or len(qids) != len(set(qids))
            or any(_QID.fullmatch(qid) is None for qid in qids)
        ):
            raise WikidataTransportResponseInvalidError
        # Action API language keys are lowercase, unlike BCP47 UI tags. An
        # unrecognized mixed-case code silently omits the localized terms.
        provider_language = language.lower()
        languages = (
            "en|mul" if provider_language == "en" else f"{provider_language}|en|mul"
        )
        return await self._request(
            "match_enrichment",
            (
                ("action", "wbgetentities"),
                ("format", "json"),
                ("formatversion", "2"),
                ("ids", "|".join(qids)),
                ("props", "labels|aliases|claims"),
                ("languages", languages),
                ("languagefallback", "1"),
                ("uselang", "en"),
                *self._lag_parameters(),
            ),
            timeout_seconds=timeout_seconds,
        )
