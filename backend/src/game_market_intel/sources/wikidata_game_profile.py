"""One exact-QID, credential-free Wikidata game-profile source."""

from __future__ import annotations

import asyncio
import json
import re
from collections.abc import Awaitable, Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from typing import Annotated, Any, Literal, Protocol, TypedDict, cast
from urllib.parse import urlsplit

import httpx
from pydantic import Field

from game_market_intel.identity.models import normalize_bounded_text

WIKIDATA_GAME_PROFILE_API_URL = "https://www.wikidata.org/w/api.php"
WIKIDATA_GAME_PROFILE_USER_AGENT = (
    "GameMarketIntelligenceAgent-WikidataProfile/0.1 "
    "(https://github.com/Josh-Gamer/game-market-intelligence-agent)"
)
WIKIDATA_GAME_PROFILE_RESPONSE_BYTES = 1_572_864
WIKIDATA_GAME_PROFILE_CONTENT_BYTES = 32_000
WIKIDATA_GAME_PROFILE_STAGE_TIMEOUT_SECONDS = 8.0
WIKIDATA_GAME_PROFILE_PRIMARY_TIMEOUT_SECONDS = 10.0
WIKIDATA_GAME_PROFILE_OVERALL_TIMEOUT_SECONDS = 16.0
WIKIDATA_LINKED_LABEL_RESPONSE_BYTES = 262_144
WIKIDATA_LINKED_LABEL_STAGE_TIMEOUT_SECONDS = 5.0
WIKIDATA_LINKED_LABEL_QID_CAP = 32
WIKIDATA_CLAIM_RECEIVE_CAP = 64
WIKIDATA_PROPERTY_PROJECTED_CAP = 12
WIKIDATA_ALIASES_PROJECTED_CAP = 12
WIKIDATA_PROJECTION_SCHEMA: Literal["wikidata_game_profile_source_v1"] = (
    "wikidata_game_profile_source_v1"
)

_QID = re.compile(r"^Q[1-9][0-9]*$")
_PROPERTY = re.compile(r"^P[1-9][0-9]*$")
_IGDB_NUMERIC_GAME_ID = re.compile(r"^[1-9][0-9]{0,5}$")
_LANGUAGE = re.compile(r"^[A-Za-z]{2,3}(?:-[A-Za-z0-9]{1,8})*$")
_TIME = re.compile(
    r"^(?P<sign>[+-])(?P<year>[0-9]{1,16})-(?P<month>[0-9]{2})-"
    r"(?P<day>[0-9]{2})T(?P<hour>[0-9]{2}):(?P<minute>[0-9]{2}):"
    r"(?P<second>[0-9]{2})Z$"
)
_HTML = re.compile(r"<[^>]*>")

WikidataGameProfileErrorCategory = Literal[
    "source_timeout",
    "source_rate_limited",
    "source_upstream",
    "source_response_invalid",
]

WikidataGameProfileProjectionStage = Literal[
    "entity_missing",
    "entity_envelope",
    "labels",
    "descriptions",
    "aliases",
    "claims_envelope",
    "instance_of_claims",
    "publication_date_claims",
    "developer_claims",
    "publisher_claims",
    "platform_claims",
    "genre_claims",
    "series_claims",
    "game_mode_claims",
    "official_website_claims",
    "monolingual_title_claims",
    "steam_external_identifier_claims",
    "igdb_external_identifier_claims",
    "projection_finalize",
    "content_bound",
    "exact_qid_projection_unclassified",
    "match_enrichment_post_projection",
]

WIKIDATA_GAME_PROFILE_PROJECTION_STAGES: tuple[
    WikidataGameProfileProjectionStage, ...
] = (
    "entity_missing",
    "entity_envelope",
    "labels",
    "descriptions",
    "aliases",
    "claims_envelope",
    "instance_of_claims",
    "publication_date_claims",
    "developer_claims",
    "publisher_claims",
    "platform_claims",
    "genre_claims",
    "series_claims",
    "game_mode_claims",
    "official_website_claims",
    "monolingual_title_claims",
    "steam_external_identifier_claims",
    "igdb_external_identifier_claims",
    "projection_finalize",
    "content_bound",
    "exact_qid_projection_unclassified",
    "match_enrichment_post_projection",
)


@dataclass(frozen=True)
class WikidataGameProfileHttpResponse:
    status_code: int
    content_type: str | None
    content_length: str | None
    retry_after_present: bool
    body: bytes


class WikidataGameProfileTransportTimeoutError(Exception):
    """A bounded Wikidata request exceeded its stage deadline."""


class WikidataGameProfileTransportUpstreamError(Exception):
    """A bounded Wikidata request failed without a trusted response."""


class WikidataGameProfileTransportResponseInvalidError(Exception):
    """A bounded Wikidata response violated its declared or streamed bound."""


class WikidataGameProfileClient(Protocol):
    async def get_entity(
        self, qid: str, language: str, *, timeout_seconds: float
    ) -> WikidataGameProfileHttpResponse: ...

    async def get_linked_item_labels(
        self,
        qids: tuple[str, ...],
        language: str,
        *,
        timeout_seconds: float,
    ) -> WikidataGameProfileHttpResponse: ...


class _TransportOptions(TypedDict, total=False):
    transport: httpx.AsyncBaseTransport


class HttpxWikidataGameProfileClient:
    """Production client for the primary entity GET and optional labels-only batch."""

    def __init__(
        self,
        on_entity_request: Callable[[httpx.Request], Awaitable[None]] | None = None,
        on_labels_request: Callable[[httpx.Request], Awaitable[None]] | None = None,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._on_entity_request = on_entity_request
        self._on_labels_request = on_labels_request
        self._transport_options: _TransportOptions = (
            {} if transport is None else {"transport": transport}
        )

    @staticmethod
    def _request_hooks(
        observer: Callable[[httpx.Request], Awaitable[None]] | None,
    ) -> dict[str, list[Callable[[httpx.Request], Awaitable[None]]]] | None:
        if observer is None:
            return None

        async def observe(request: httpx.Request) -> None:
            try:
                await observer(request)
            except Exception:
                # Fail this attempt safely; the owning context still closes.
                raise WikidataGameProfileTransportUpstreamError from None

        return {"request": [observe]}

    async def get_entity(
        self, qid: str, language: str, *, timeout_seconds: float
    ) -> WikidataGameProfileHttpResponse:
        languages = "en" if language == "en" else f"{language}|en"
        params = (
            ("action", "wbgetentities"),
            ("format", "json"),
            ("formatversion", "2"),
            ("ids", qid),
            ("props", "labels|descriptions|aliases|claims"),
            ("languages", languages),
            ("languagefallback", "1"),
            ("uselang", "en"),
            ("maxlag", "5"),
        )
        try:
            async with httpx.AsyncClient(
                auth=None,
                cookies={},
                follow_redirects=False,
                timeout=httpx.Timeout(timeout_seconds),
                trust_env=False,
                **self._transport_options,
                event_hooks=self._request_hooks(self._on_entity_request),
            ) as client:
                async with client.stream(
                    "GET",
                    WIKIDATA_GAME_PROFILE_API_URL,
                    headers={
                        "Accept": "application/json",
                        "Accept-Encoding": "gzip",
                        "User-Agent": WIKIDATA_GAME_PROFILE_USER_AGENT,
                    },
                    params=params,
                ) as response:
                    content_length = response.headers.get("Content-Length")
                    _validate_declared_length(content_length)
                    chunks: list[bytes] = []
                    received = 0
                    async for chunk in response.aiter_bytes():
                        received += len(chunk)
                        if received > WIKIDATA_GAME_PROFILE_RESPONSE_BYTES:
                            raise WikidataGameProfileTransportResponseInvalidError
                        chunks.append(chunk)
                    return WikidataGameProfileHttpResponse(
                        status_code=response.status_code,
                        content_type=response.headers.get("Content-Type"),
                        content_length=content_length,
                        retry_after_present="Retry-After" in response.headers,
                        body=b"".join(chunks),
                    )
        except WikidataGameProfileTransportResponseInvalidError:
            raise
        except httpx.TimeoutException as exc:
            raise WikidataGameProfileTransportTimeoutError from exc
        except httpx.HTTPError as exc:
            raise WikidataGameProfileTransportUpstreamError from exc

    async def get_linked_item_labels(
        self,
        qids: tuple[str, ...],
        language: str,
        *,
        timeout_seconds: float,
    ) -> WikidataGameProfileHttpResponse:
        if (
            not 1 <= len(qids) <= WIKIDATA_LINKED_LABEL_QID_CAP
            or len(qids) != len(set(qids))
            or any(_QID.fullmatch(qid) is None for qid in qids)
        ):
            raise WikidataGameProfileTransportResponseInvalidError
        languages = "en" if language == "en" else f"{language}|en"
        params = (
            ("action", "wbgetentities"),
            ("format", "json"),
            ("formatversion", "2"),
            ("ids", "|".join(qids)),
            ("props", "labels"),
            ("languages", languages),
            ("languagefallback", "1"),
            ("uselang", "en"),
            ("maxlag", "5"),
        )
        try:
            async with httpx.AsyncClient(
                auth=None,
                cookies={},
                follow_redirects=False,
                timeout=httpx.Timeout(timeout_seconds),
                trust_env=False,
                **self._transport_options,
                event_hooks=self._request_hooks(self._on_labels_request),
            ) as client:
                async with client.stream(
                    "GET",
                    WIKIDATA_GAME_PROFILE_API_URL,
                    headers={
                        "Accept": "application/json",
                        "Accept-Encoding": "gzip",
                        "User-Agent": WIKIDATA_GAME_PROFILE_USER_AGENT,
                    },
                    params=params,
                ) as response:
                    content_length = response.headers.get("Content-Length")
                    _validate_declared_length(
                        content_length,
                        maximum_bytes=WIKIDATA_LINKED_LABEL_RESPONSE_BYTES,
                    )
                    chunks: list[bytes] = []
                    received = 0
                    async for chunk in response.aiter_bytes():
                        received += len(chunk)
                        if received > WIKIDATA_LINKED_LABEL_RESPONSE_BYTES:
                            raise WikidataGameProfileTransportResponseInvalidError
                        chunks.append(chunk)
                    return WikidataGameProfileHttpResponse(
                        status_code=response.status_code,
                        content_type=response.headers.get("Content-Type"),
                        content_length=content_length,
                        retry_after_present="Retry-After" in response.headers,
                        body=b"".join(chunks),
                    )
        except WikidataGameProfileTransportResponseInvalidError:
            raise
        except httpx.TimeoutException as exc:
            raise WikidataGameProfileTransportTimeoutError from exc
        except httpx.HTTPError as exc:
            raise WikidataGameProfileTransportUpstreamError from exc


def _validate_declared_length(
    value: str | None,
    *,
    maximum_bytes: int = WIKIDATA_GAME_PROFILE_RESPONSE_BYTES,
) -> None:
    if value is None:
        return
    try:
        declared = int(value, 10)
    except ValueError as exc:
        raise WikidataGameProfileTransportResponseInvalidError from exc
    if declared < 0 or declared > maximum_bytes:
        raise WikidataGameProfileTransportResponseInvalidError


@dataclass(frozen=True)
class WikidataProjectionLimitationEvent:
    code: str
    detail: str
    property_id: str | None = None

    def canonical_dict(self) -> dict[str, str]:
        result = {"code": self.code, "detail": self.detail}
        if self.property_id is not None:
            result["property_id"] = self.property_id
        return result


@dataclass(frozen=True)
class WikidataItemValue:
    qid: str
    entity_url: str
    label: str | None = None
    label_language: str | None = None

    def canonical_dict(self) -> dict[str, str | None]:
        return {
            "entity_url": self.entity_url,
            "label": self.label,
            "label_language": self.label_language,
            "qid": self.qid,
        }


@dataclass(frozen=True)
class WikidataTimeValue:
    source_time: str
    display: str
    precision: int
    calendarmodel: str
    before: int
    after: int
    timezone: int

    def canonical_dict(self) -> dict[str, object]:
        return {
            "after": self.after,
            "before": self.before,
            "calendarmodel": self.calendarmodel,
            "display": self.display,
            "precision": self.precision,
            "source_time": self.source_time,
            "timezone": self.timezone,
        }


@dataclass(frozen=True)
class WikidataMonolingualTextValue:
    language: str
    text: str

    def canonical_dict(self) -> dict[str, str]:
        return {"language": self.language, "text": self.text}


@dataclass(frozen=True)
class WikidataContextSnak:
    property_id: str
    snaktype: Literal["value", "somevalue", "novalue"]
    datatype: str
    value: (
        WikidataItemValue
        | WikidataTimeValue
        | WikidataMonolingualTextValue
        | str
        | None
    )

    def canonical_dict(self) -> dict[str, object]:
        return {
            "property_id": self.property_id,
            "snaktype": self.snaktype,
            "datatype": self.datatype,
            "value": self.value.canonical_dict()
            if isinstance(
                self.value,
                (WikidataItemValue, WikidataTimeValue, WikidataMonolingualTextValue),
            )
            else self.value,
        }


@dataclass(frozen=True)
class WikidataStatementReference:
    reference_hash: str | None
    snaks: tuple[WikidataContextSnak, ...]

    def canonical_dict(self) -> dict[str, object]:
        return {
            "reference_hash": self.reference_hash,
            "snaks": [snak.canonical_dict() for snak in self.snaks],
        }


@dataclass(frozen=True)
class WikidataStatementContext:
    statement_id: str | None
    rank: Literal["preferred", "normal"]
    mainsnak: WikidataContextSnak
    qualifiers: tuple[WikidataContextSnak, ...]
    references: tuple[WikidataStatementReference, ...]

    def canonical_dict(self) -> dict[str, object]:
        return {
            "statement_id": self.statement_id,
            "rank": self.rank,
            "mainsnak": self.mainsnak.canonical_dict(),
            "qualifiers": [snak.canonical_dict() for snak in self.qualifiers],
            "references": [reference.canonical_dict() for reference in self.references],
        }


@dataclass(frozen=True)
class WikidataGameProfileProjectionV1:
    schema_version: Literal["wikidata_game_profile_source_v1"]
    qid: str
    canonical_title: str
    canonical_title_language: str
    canonical_url: str
    description: str | None
    description_language: str | None
    aliases: tuple[str, ...]
    instance_of: tuple[WikidataItemValue, ...]
    publication_dates: tuple[WikidataTimeValue, ...]
    developers: tuple[WikidataItemValue, ...]
    publishers: tuple[WikidataItemValue, ...]
    platforms: tuple[WikidataItemValue, ...]
    genres: tuple[WikidataItemValue, ...]
    series: tuple[WikidataItemValue, ...]
    game_modes: tuple[WikidataItemValue, ...]
    official_websites: tuple[str, ...]
    titles: tuple[WikidataMonolingualTextValue, ...]
    steam_application_ids: tuple[str, ...]
    igdb_game_ids: tuple[str, ...]
    projection_limitations: tuple[dict[str, str], ...]
    statement_contexts: Annotated[
        tuple[WikidataStatementContext, ...] | None,
        Field(exclude_if=lambda value: value is None),
    ] = None

    def canonical_dict(self) -> dict[str, object]:
        return {
            **(
                {
                    "statement_contexts": [
                        row.canonical_dict() for row in self.statement_contexts
                    ]
                }
                if self.statement_contexts is not None
                else {}
            ),
            "aliases": list(self.aliases),
            "canonical_title": self.canonical_title,
            "canonical_title_language": self.canonical_title_language,
            "canonical_url": self.canonical_url,
            "description": self.description,
            "description_language": self.description_language,
            "developers": [value.canonical_dict() for value in self.developers],
            "game_modes": [value.canonical_dict() for value in self.game_modes],
            "genres": [value.canonical_dict() for value in self.genres],
            "igdb_game_ids": list(self.igdb_game_ids),
            "instance_of": [value.canonical_dict() for value in self.instance_of],
            "official_websites": list(self.official_websites),
            "platforms": [value.canonical_dict() for value in self.platforms],
            "projection_limitations": list(self.projection_limitations),
            "publication_dates": [
                value.canonical_dict() for value in self.publication_dates
            ],
            "publishers": [value.canonical_dict() for value in self.publishers],
            "qid": self.qid,
            "schema_version": self.schema_version,
            "series": [value.canonical_dict() for value in self.series],
            "steam_application_ids": list(self.steam_application_ids),
            "titles": [value.canonical_dict() for value in self.titles],
        }


@dataclass(frozen=True)
class ProjectedWikidataGameProfile:
    qid: str
    title: str
    title_language: str
    canonical_url: str
    retrieved_at: datetime
    content_text: str
    structured_projection: WikidataGameProfileProjectionV1
    limitation_events: tuple[WikidataProjectionLimitationEvent, ...]
    title_candidates: tuple[str, ...]


@dataclass(frozen=True)
class WikidataGameProfileSourceError(Exception):
    category: WikidataGameProfileErrorCategory
    message: str
    status_code: int


class WikidataGameProfileProjectionError(ValueError):
    """The exact-QID entity could not be projected atomically."""

    def __init__(
        self,
        *,
        stage: WikidataGameProfileProjectionStage | None = None,
    ) -> None:
        super().__init__()
        self.stage = stage


@contextmanager
def _projection_failure_stage(
    stage: WikidataGameProfileProjectionStage,
) -> Iterator[None]:
    try:
        yield
    except WikidataGameProfileProjectionError as exc:
        if exc.stage is not None:
            raise
        raise WikidataGameProfileProjectionError(stage=stage) from exc
    except Exception as exc:
        raise WikidataGameProfileProjectionError(stage=stage) from exc


_PROPERTY_TYPES: dict[str, str] = {
    "P31": "wikibase-item",
    "P577": "time",
    "P178": "wikibase-item",
    "P123": "wikibase-item",
    "P400": "wikibase-item",
    "P136": "wikibase-item",
    "P179": "wikibase-item",
    "P404": "wikibase-item",
    "P856": "url",
    "P1476": "monolingualtext",
    "P1733": "external-id",
    "P5794": "external-id",
}

_LINKED_ITEM_PROPERTY_FIELDS: tuple[tuple[str, str], ...] = (
    ("P31", "instance_of"),
    ("P178", "developers"),
    ("P123", "publishers"),
    ("P400", "platforms"),
    ("P136", "genres"),
    ("P179", "series"),
    ("P404", "game_modes"),
)


def _mapping(value: Any) -> Mapping[str, Any]:
    if type(value) is not dict:
        raise WikidataGameProfileProjectionError
    return cast(Mapping[str, Any], value)


def _sequence(value: Any, maximum: int) -> Sequence[Any]:
    if type(value) is not list or len(value) > maximum:
        raise WikidataGameProfileProjectionError
    return cast(Sequence[Any], value)


def _safe_text(
    value: Any, *, maximum_scalars: int, maximum_bytes: int, allow_html: bool = False
) -> str:
    try:
        normalized = normalize_bounded_text(
            value,
            minimum_scalars=1,
            maximum_scalars=maximum_scalars,
            maximum_bytes=maximum_bytes,
        )
    except ValueError as exc:
        raise WikidataGameProfileProjectionError from exc
    if value != normalized or (not allow_html and _HTML.search(normalized)):
        raise WikidataGameProfileProjectionError
    return normalized


def _language(value: Any) -> str:
    if type(value) is not str or _LANGUAGE.fullmatch(value) is None:
        raise WikidataGameProfileProjectionError
    return value.lower()


def _qid(value: Any) -> str:
    if type(value) is not str or _QID.fullmatch(value) is None:
        raise WikidataGameProfileProjectionError
    return value


def _safe_url(value: Any) -> str:
    text = _safe_text(value, maximum_scalars=500, maximum_bytes=2_000)
    parsed = urlsplit(text)
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or any(ord(character) < 0x20 for character in text)
    ):
        raise WikidataGameProfileProjectionError
    return text


def _terms(
    value: Any,
    *,
    maximum_scalars: int,
    maximum_bytes: int,
    allow_mul_fallback: bool = False,
) -> dict[str, tuple[str, str]]:
    mapping = _mapping(value)
    term_cap = 3 if allow_mul_fallback and "mul" in mapping else 2
    if len(mapping) > term_cap:
        raise WikidataGameProfileProjectionError
    result: dict[str, tuple[str, str]] = {}
    for key, raw in mapping.items():
        requested_key = _language(key)
        term = _mapping(raw)
        if not set(term).issubset(
            {"language", "value", "for-language", "source-language"}
        ):
            raise WikidataGameProfileProjectionError
        actual_language = _language(term.get("language"))
        for_language = (
            _language(term["for-language"]) if "for-language" in term else None
        )
        if "source-language" in term:
            _language(term["source-language"])
        if actual_language == "mul" and (
            not allow_mul_fallback
            or (
                for_language != requested_key
                and not (requested_key == "mul" and for_language is None)
            )
        ):
            raise WikidataGameProfileProjectionError
        result[requested_key] = (
            actual_language,
            _safe_text(
                term.get("value"),
                maximum_scalars=maximum_scalars,
                maximum_bytes=maximum_bytes,
            ),
        )
    return result


def _aliases(
    value: Any,
) -> tuple[tuple[str, ...], list[WikidataProjectionLimitationEvent]]:
    mapping = _mapping(value)
    alias_language_cap = 3 if "mul" in mapping else 2
    if len(mapping) > alias_language_cap:
        raise WikidataGameProfileProjectionError
    projected: list[str] = []
    limitations: list[WikidataProjectionLimitationEvent] = []
    received = 0
    for key, raw_values in mapping.items():
        _language(key)
        rows = _sequence(raw_values, WIKIDATA_CLAIM_RECEIVE_CAP)
        received += len(rows)
        for raw in rows:
            term = _mapping(raw)
            if set(term) != {"language", "value"}:
                raise WikidataGameProfileProjectionError
            _language(term["language"])
            text = _safe_text(term["value"], maximum_scalars=180, maximum_bytes=720)
            if (
                len(projected) < WIKIDATA_ALIASES_PROJECTED_CAP
                and text not in projected
            ):
                projected.append(text)
    if received > WIKIDATA_ALIASES_PROJECTED_CAP:
        limitations.append(
            WikidataProjectionLimitationEvent(
                "aliases_projected_bound",
                f"Projected {len(projected)} of {received} received aliases.",
            )
        )
    return tuple(projected), limitations


def _p9043_qualifier_values(
    raw_values: Any,
    *,
    limitations: list[WikidataProjectionLimitationEvent] | None,
) -> tuple[str, ...]:
    result: list[str] = []
    for raw in _sequence(raw_values, WIKIDATA_CLAIM_RECEIVE_CAP):
        snak = _mapping(raw)
        if not set(snak).issubset(
            {"snaktype", "property", "hash", "datatype", "datavalue"}
        ):
            raise WikidataGameProfileProjectionError
        if snak.get("property") != "P9043" or snak.get("datatype") != "external-id":
            raise WikidataGameProfileProjectionError
        snaktype = snak.get("snaktype")
        if snaktype in {"somevalue", "novalue"}:
            if limitations is not None:
                limitations.append(
                    WikidataProjectionLimitationEvent(
                        f"{snaktype}_omitted",
                        f"A {snaktype} qualifier was omitted.",
                        "P9043",
                    )
                )
            continue
        if snaktype != "value" or "datavalue" not in snak:
            raise WikidataGameProfileProjectionError
        datavalue = _mapping(snak["datavalue"])
        if set(datavalue) != {"type", "value"} or datavalue.get("type") != "string":
            raise WikidataGameProfileProjectionError
        value = _safe_text(datavalue.get("value"), maximum_scalars=6, maximum_bytes=6)
        if _IGDB_NUMERIC_GAME_ID.fullmatch(value) is None:
            raise WikidataGameProfileProjectionError
        result.append(value)
    return tuple(result)


def _validate_qualifiers_and_references(
    statement: Mapping[str, Any],
    *,
    interpreted_qualifier_properties: frozenset[str] = frozenset(),
) -> bool:
    present = False
    if "qualifiers" in statement:
        qualifiers = _mapping(statement["qualifiers"])
        if len(qualifiers) > 32:
            raise WikidataGameProfileProjectionError
        for property_id, values in qualifiers.items():
            if _PROPERTY.fullmatch(property_id) is None:
                raise WikidataGameProfileProjectionError
            if property_id in interpreted_qualifier_properties:
                if property_id != "P9043":
                    raise WikidataGameProfileProjectionError
                _p9043_qualifier_values(values, limitations=None)
            else:
                _sequence(values, WIKIDATA_CLAIM_RECEIVE_CAP)
        present = any(
            property_id not in interpreted_qualifier_properties
            for property_id in qualifiers
        )
    if "qualifiers-order" in statement:
        for property_id in _sequence(statement["qualifiers-order"], 32):
            if type(property_id) is not str or _PROPERTY.fullmatch(property_id) is None:
                raise WikidataGameProfileProjectionError
    if "references" in statement:
        references = _sequence(statement["references"], WIKIDATA_CLAIM_RECEIVE_CAP)
        for raw in references:
            reference = _mapping(raw)
            if not set(reference).issubset({"hash", "snaks", "snaks-order"}):
                raise WikidataGameProfileProjectionError
            snaks = _mapping(reference.get("snaks", {}))
            if len(snaks) > 32:
                raise WikidataGameProfileProjectionError
            for property_id, values in snaks.items():
                if _PROPERTY.fullmatch(property_id) is None:
                    raise WikidataGameProfileProjectionError
                _sequence(values, WIKIDATA_CLAIM_RECEIVE_CAP)
            if "snaks-order" in reference:
                _sequence(reference["snaks-order"], 32)
        present = present or bool(references)
    return present


def _ranked_statements(
    claims: Mapping[str, Any],
    property_id: str,
    limitations: list[WikidataProjectionLimitationEvent],
    *,
    interpreted_qualifier_properties: frozenset[str] = frozenset(),
) -> tuple[Mapping[str, Any], ...]:
    if property_id not in claims:
        return ()
    statements = _sequence(claims[property_id], WIKIDATA_CLAIM_RECEIVE_CAP)
    validated: list[tuple[Mapping[str, Any], str]] = []
    qualifier_or_reference = False
    for raw_statement in statements:
        statement = _mapping(raw_statement)
        if not set(statement).issubset(
            {
                "id",
                "type",
                "rank",
                "mainsnak",
                "qualifiers",
                "qualifiers-order",
                "references",
            }
        ):
            raise WikidataGameProfileProjectionError
        if statement.get("type") != "statement" or statement.get("rank") not in {
            "preferred",
            "normal",
            "deprecated",
        }:
            raise WikidataGameProfileProjectionError
        qualifier_or_reference |= _validate_qualifiers_and_references(
            statement,
            interpreted_qualifier_properties=interpreted_qualifier_properties,
        )
        rank = cast(str, statement["rank"])
        if rank == "deprecated":
            limitations.append(
                WikidataProjectionLimitationEvent(
                    "deprecated_rank_omitted",
                    "A deprecated statement was omitted.",
                    property_id,
                )
            )
            continue
        snak = _mapping(statement.get("mainsnak"))
        if not set(snak).issubset(
            {"snaktype", "property", "hash", "datatype", "datavalue"}
        ):
            raise WikidataGameProfileProjectionError
        if (
            snak.get("property") != property_id
            or snak.get("datatype") != _PROPERTY_TYPES[property_id]
        ):
            raise WikidataGameProfileProjectionError
        snaktype = snak.get("snaktype")
        if snaktype in {"somevalue", "novalue"}:
            limitations.append(
                WikidataProjectionLimitationEvent(
                    f"{snaktype}_omitted",
                    f"A {snaktype} statement was omitted.",
                    property_id,
                )
            )
            continue
        if snaktype != "value" or "datavalue" not in snak:
            raise WikidataGameProfileProjectionError
        validated.append((statement, rank))
    if qualifier_or_reference:
        limitations.append(
            WikidataProjectionLimitationEvent(
                "qualifiers_references_not_interpreted",
                "Received qualifiers or references were validated structurally but "
                "not interpreted or retained.",
                property_id,
            )
        )
    preferred = [row for row in validated if row[1] == "preferred"]
    selected = preferred or [row for row in validated if row[1] == "normal"]
    if preferred and len(validated) != len(preferred):
        limitations.append(
            WikidataProjectionLimitationEvent(
                "normal_rank_omitted",
                "Normal-rank statements were omitted because preferred-rank "
                "statements exist.",
                property_id,
            )
        )
    projected = selected[:WIKIDATA_PROPERTY_PROJECTED_CAP]
    if len(selected) > WIKIDATA_PROPERTY_PROJECTED_CAP:
        limitations.append(
            WikidataProjectionLimitationEvent(
                "property_projected_bound",
                f"Projected {len(projected)} of {len(selected)} best-rank statements.",
                property_id,
            )
        )
    return tuple(statement for statement, _rank in projected)


def _ranked_values(
    claims: Mapping[str, Any],
    property_id: str,
    limitations: list[WikidataProjectionLimitationEvent],
) -> tuple[tuple[Any, str], ...]:
    statements = _ranked_statements(claims, property_id, limitations)
    return tuple(
        (
            _mapping(statement["mainsnak"])["datavalue"],
            cast(str, statement["rank"]),
        )
        for statement in statements
    )


def _igdb_numeric_identifier_values(
    claims: Mapping[str, Any],
    limitations: list[WikidataProjectionLimitationEvent],
) -> tuple[str, ...]:
    statements = _ranked_statements(
        claims,
        "P5794",
        limitations,
        interpreted_qualifier_properties=frozenset({"P9043"}),
    )
    received: list[str] = []
    for statement in statements:
        snak = _mapping(statement["mainsnak"])
        _string_values(
            ((snak["datavalue"], cast(str, statement["rank"])),),
            kind="external-id",
        )
        qualifiers = _mapping(statement.get("qualifiers", {}))
        if "P9043" in qualifiers:
            received.extend(
                _p9043_qualifier_values(
                    qualifiers["P9043"],
                    limitations=limitations,
                )
            )
    unique = tuple(dict.fromkeys(received))
    projected = unique[:WIKIDATA_PROPERTY_PROJECTED_CAP]
    if len(unique) > WIKIDATA_PROPERTY_PROJECTED_CAP:
        limitations.append(
            WikidataProjectionLimitationEvent(
                "property_projected_bound",
                f"Projected {len(projected)} of {len(unique)} best-rank values.",
                "P9043",
            )
        )
    return projected


def _item_values(rows: tuple[tuple[Any, str], ...]) -> tuple[WikidataItemValue, ...]:
    result: list[WikidataItemValue] = []
    for raw, _rank in rows:
        datavalue = _mapping(raw)
        if datavalue.get("type") != "wikibase-entityid":
            raise WikidataGameProfileProjectionError
        value = _mapping(datavalue.get("value"))
        if (
            not set(value).issubset({"entity-type", "numeric-id", "id"})
            or value.get("entity-type") != "item"
        ):
            raise WikidataGameProfileProjectionError
        qid = _qid(value.get("id"))
        numeric = value.get("numeric-id")
        if type(numeric) is not int or numeric < 1 or qid != f"Q{numeric}":
            raise WikidataGameProfileProjectionError
        result.append(WikidataItemValue(qid, f"https://www.wikidata.org/wiki/{qid}"))
    return tuple(result)


def _time_display(source_time: str, precision: int) -> str:
    matched = _TIME.fullmatch(source_time)
    if matched is None or not 0 <= precision <= 14:
        raise WikidataGameProfileProjectionError
    year = ("-" if matched["sign"] == "-" else "") + matched["year"]
    if precision == 9:
        return year
    if precision == 10:
        return f"{year}-{matched['month']}"
    if precision == 11:
        return f"{year}-{matched['month']}-{matched['day']}"
    if precision == 12:
        return f"{year}-{matched['month']}-{matched['day']} {matched['hour']}:00"
    if precision == 13:
        return (
            f"{year}-{matched['month']}-{matched['day']} "
            f"{matched['hour']}:{matched['minute']}"
        )
    if precision == 14:
        return source_time
    return f"{source_time} (Wikidata precision {precision})"


def _time_values(rows: tuple[tuple[Any, str], ...]) -> tuple[WikidataTimeValue, ...]:
    result: list[WikidataTimeValue] = []
    for raw, _rank in rows:
        datavalue = _mapping(raw)
        if datavalue.get("type") != "time":
            raise WikidataGameProfileProjectionError
        value = _mapping(datavalue.get("value"))
        if set(value) != {
            "time",
            "timezone",
            "before",
            "after",
            "precision",
            "calendarmodel",
        }:
            raise WikidataGameProfileProjectionError
        source_time = cast(str, value["time"])
        precision = value["precision"]
        before = value["before"]
        after = value["after"]
        timezone = value["timezone"]
        if any(type(item) is not int for item in (precision, before, after, timezone)):
            raise WikidataGameProfileProjectionError
        calendar = _safe_url(value["calendarmodel"])
        result.append(
            WikidataTimeValue(
                source_time,
                _time_display(source_time, precision),
                precision,
                calendar,
                before,
                after,
                timezone,
            )
        )
    return tuple(result)


def _string_values(
    rows: tuple[tuple[Any, str], ...], *, kind: Literal["url", "external-id"]
) -> tuple[str, ...]:
    result: list[str] = []
    for raw, _rank in rows:
        datavalue = _mapping(raw)
        if datavalue.get("type") != "string":
            raise WikidataGameProfileProjectionError
        value = datavalue.get("value")
        text = (
            _safe_url(value)
            if kind == "url"
            else _safe_text(value, maximum_scalars=200, maximum_bytes=800)
        )
        result.append(text)
    return tuple(result)


def _monolingual_values(
    rows: tuple[tuple[Any, str], ...],
) -> tuple[WikidataMonolingualTextValue, ...]:
    result: list[WikidataMonolingualTextValue] = []
    for raw, _rank in rows:
        datavalue = _mapping(raw)
        if datavalue.get("type") != "monolingualtext":
            raise WikidataGameProfileProjectionError
        value = _mapping(datavalue.get("value"))
        if set(value) != {"text", "language"}:
            raise WikidataGameProfileProjectionError
        result.append(
            WikidataMonolingualTextValue(
                _language(value["language"]),
                _safe_text(value["text"], maximum_scalars=180, maximum_bytes=720),
            )
        )
    return tuple(result)


def _select_term(
    terms: Mapping[str, tuple[str, str]], requested_language: str
) -> tuple[str, str]:
    direct = terms.get(requested_language)
    if direct is not None and direct[0] in {requested_language, "mul"}:
        return direct[1], direct[0]
    english = terms.get("en")
    if english is not None and english[0] in {"en", "mul"}:
        return english[1], english[0]
    fallback = terms.get(requested_language)
    if fallback is not None and fallback[0] == "en":
        return fallback[1], fallback[0]
    raise WikidataGameProfileProjectionError


def project_wikidata_game_profile(
    payload: Any,
    requested_qid: str,
    requested_language: str,
    *,
    retrieved_at: datetime,
    include_statement_contexts: bool = False,
) -> ProjectedWikidataGameProfile:
    try:
        return _project_wikidata_game_profile(
            payload,
            requested_qid,
            requested_language,
            retrieved_at=retrieved_at,
            include_statement_contexts=include_statement_contexts,
        )
    except WikidataGameProfileProjectionError as exc:
        if exc.stage is not None:
            raise
        raise WikidataGameProfileProjectionError(
            stage="exact_qid_projection_unclassified"
        ) from exc
    except Exception as exc:
        raise WikidataGameProfileProjectionError(
            stage="exact_qid_projection_unclassified"
        ) from exc


def _project_wikidata_game_profile(
    payload: Any,
    requested_qid: str,
    requested_language: str,
    *,
    retrieved_at: datetime,
    include_statement_contexts: bool = False,
) -> ProjectedWikidataGameProfile:
    with _projection_failure_stage("entity_envelope"):
        qid = _qid(requested_qid)
        language = _language(requested_language)
        top = _mapping(payload)
        if not set(top).issubset({"entities", "success"}) or "entities" not in top:
            raise WikidataGameProfileProjectionError
        entities = _mapping(top["entities"])
        if len(entities) != 1 or qid not in entities:
            raise WikidataGameProfileProjectionError
        entity = _mapping(entities[qid])
        allowed_entity_keys = {
            "pageid",
            "ns",
            "title",
            "lastrevid",
            "modified",
            "type",
            "id",
            "labels",
            "descriptions",
            "aliases",
            "claims",
            "sitelinks",
            "missing",
            "deleted",
            "redirects",
        }
        if not set(entity).issubset(allowed_entity_keys):
            raise WikidataGameProfileProjectionError
        if (
            entity.get("id") != qid
            or entity.get("type") != "item"
            or entity.get("missing") is not None
            or entity.get("deleted") is not None
            or "redirects" in entity
        ):
            raise WikidataGameProfileProjectionError

    with _projection_failure_stage("labels"):
        labels = _terms(
            entity.get("labels", {}),
            maximum_scalars=180,
            maximum_bytes=720,
            allow_mul_fallback=True,
        )
        title, title_language = _select_term(labels, language)

    with _projection_failure_stage("descriptions"):
        descriptions = _terms(
            entity.get("descriptions", {}),
            maximum_scalars=1_000,
            maximum_bytes=4_000,
        )
        description_row = descriptions.get(language)
        if description_row is None or description_row[0] not in {language, "en"}:
            description_row = descriptions.get("en")
        description = None if description_row is None else description_row[1]
        description_language = None if description_row is None else description_row[0]

    with _projection_failure_stage("aliases"):
        aliases, alias_limitations = _aliases(entity.get("aliases", {}))

    with _projection_failure_stage("claims_envelope"):
        claims = _mapping(entity.get("claims", {}))
        if len(claims) > 256 or any(
            type(key) is not str or _PROPERTY.fullmatch(key) is None for key in claims
        ):
            raise WikidataGameProfileProjectionError

    limitations = list(alias_limitations)
    with _projection_failure_stage("instance_of_claims"):
        instance_of = _item_values(_ranked_values(claims, "P31", limitations))
    with _projection_failure_stage("publication_date_claims"):
        publication_dates = _time_values(_ranked_values(claims, "P577", limitations))
    with _projection_failure_stage("developer_claims"):
        developers = _item_values(_ranked_values(claims, "P178", limitations))
    with _projection_failure_stage("publisher_claims"):
        publishers = _item_values(_ranked_values(claims, "P123", limitations))
    with _projection_failure_stage("platform_claims"):
        platforms = _item_values(_ranked_values(claims, "P400", limitations))
    with _projection_failure_stage("genre_claims"):
        genres = _item_values(_ranked_values(claims, "P136", limitations))
    with _projection_failure_stage("series_claims"):
        series = _item_values(_ranked_values(claims, "P179", limitations))
    with _projection_failure_stage("game_mode_claims"):
        game_modes = _item_values(_ranked_values(claims, "P404", limitations))
    with _projection_failure_stage("official_website_claims"):
        websites = _string_values(
            _ranked_values(claims, "P856", limitations), kind="url"
        )
    with _projection_failure_stage("monolingual_title_claims"):
        titles = _monolingual_values(_ranked_values(claims, "P1476", limitations))
    with _projection_failure_stage("steam_external_identifier_claims"):
        steam_ids = _string_values(
            _ranked_values(claims, "P1733", limitations), kind="external-id"
        )
    with _projection_failure_stage("igdb_external_identifier_claims"):
        igdb_ids = _igdb_numeric_identifier_values(claims, limitations)

    with _projection_failure_stage("projection_finalize"):
        canonical_url = f"https://www.wikidata.org/wiki/{qid}"
        projection = WikidataGameProfileProjectionV1(
            schema_version=WIKIDATA_PROJECTION_SCHEMA,
            qid=qid,
            canonical_title=title,
            canonical_title_language=title_language,
            canonical_url=canonical_url,
            description=description,
            description_language=description_language,
            aliases=aliases,
            instance_of=instance_of,
            publication_dates=publication_dates,
            developers=developers,
            publishers=publishers,
            platforms=platforms,
            genres=genres,
            series=series,
            game_modes=game_modes,
            official_websites=websites,
            titles=titles,
            steam_application_ids=steam_ids,
            igdb_game_ids=igdb_ids,
            projection_limitations=tuple(
                event.canonical_dict() for event in limitations
            ),
        )
        if include_statement_contexts:
            from game_market_intel.sources.wikidata_statement_context import (
                retain_statement_contexts,
            )

            projection = retain_statement_contexts(projection, claims, limitations)
        content_text = json.dumps(
            projection.canonical_dict(),
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )
        candidates = tuple(
            dict.fromkeys((title, *aliases, *(value.text for value in titles)))
        )

    with _projection_failure_stage("content_bound"):
        if (
            len(content_text.encode("utf-8", "strict"))
            > WIKIDATA_GAME_PROFILE_CONTENT_BYTES
        ):
            raise WikidataGameProfileProjectionError

    with _projection_failure_stage("projection_finalize"):
        return ProjectedWikidataGameProfile(
            qid=qid,
            title=title,
            title_language=title_language,
            canonical_url=canonical_url,
            retrieved_at=retrieved_at,
            content_text=content_text,
            structured_projection=projection,
            limitation_events=tuple(limitations),
            title_candidates=candidates,
        )


def collect_wikidata_linked_item_qids(
    projection: WikidataGameProfileProjectionV1,
) -> tuple[str, ...]:
    """Collect stable first-occurrence linked QIDs without reordering source values."""

    result: list[str] = []
    seen: set[str] = set()
    for _property_id, field_name in _LINKED_ITEM_PROPERTY_FIELDS:
        for value in cast(
            tuple[WikidataItemValue, ...], getattr(projection, field_name)
        ):
            if value.qid not in seen:
                seen.add(value.qid)
                result.append(value.qid)
    if projection.statement_contexts is not None:
        from game_market_intel.sources.wikidata_statement_context import context_snaks

        for snak in context_snaks(projection.statement_contexts):
            if isinstance(snak.value, WikidataItemValue) and snak.value.qid not in seen:
                seen.add(snak.value.qid)
                result.append(snak.value.qid)
    return tuple(result)


def _select_linked_label(
    labels: Mapping[str, tuple[str, str]], requested_language: str
) -> tuple[str, str] | None:
    direct = labels.get(requested_language)
    if direct is not None and direct[0] in {requested_language, "mul"}:
        return direct[1], direct[0]
    english = labels.get("en")
    if english is not None and english[0] in {"en", "mul"}:
        return english[1], english[0]
    fallback = labels.get(requested_language)
    if fallback is not None and fallback[0] == "en":
        return fallback[1], fallback[0]
    return None


def project_wikidata_linked_item_labels(
    payload: Any,
    requested_qids: tuple[str, ...],
    requested_language: str,
) -> dict[str, tuple[str, str]]:
    """Strictly validate one optional labels-only response in requested-QID order."""

    if not 1 <= len(requested_qids) <= WIKIDATA_LINKED_LABEL_QID_CAP or len(
        requested_qids
    ) != len(set(requested_qids)):
        raise WikidataGameProfileProjectionError
    qids = tuple(_qid(qid) for qid in requested_qids)
    language = _language(requested_language)
    top = _mapping(payload)
    if not set(top).issubset({"entities", "success"}) or "entities" not in top:
        raise WikidataGameProfileProjectionError
    entities = _mapping(top["entities"])
    if len(entities) > len(qids):
        raise WikidataGameProfileProjectionError
    requested = set(qids)
    for response_qid in entities:
        if _qid(response_qid) not in requested:
            raise WikidataGameProfileProjectionError

    selected: dict[str, tuple[str, str]] = {}
    allowed_entity_keys = {
        "pageid",
        "ns",
        "title",
        "lastrevid",
        "modified",
        "type",
        "id",
        "labels",
        "missing",
        "deleted",
        "redirects",
    }
    for qid in qids:
        raw_entity = entities.get(qid)
        if raw_entity is None:
            continue
        entity = _mapping(raw_entity)
        if not set(entity).issubset(allowed_entity_keys) or "redirects" in entity:
            raise WikidataGameProfileProjectionError
        if "id" in entity and entity["id"] != qid:
            raise WikidataGameProfileProjectionError
        if "type" in entity and entity["type"] != "item":
            raise WikidataGameProfileProjectionError
        if entity.get("missing") is not None or entity.get("deleted") is not None:
            if entity.get("labels") is not None and entity.get("labels") != {}:
                raise WikidataGameProfileProjectionError
            continue
        if entity.get("id") != qid or entity.get("type") != "item":
            raise WikidataGameProfileProjectionError
        labels = _terms(
            entity.get("labels", {}),
            maximum_scalars=180,
            maximum_bytes=720,
            allow_mul_fallback=True,
        )
        label = _select_linked_label(labels, language)
        if label is not None:
            selected[qid] = label
    return selected


def _linked_label_payload(
    response: WikidataGameProfileHttpResponse,
    requested_qids: tuple[str, ...],
    requested_language: str,
) -> dict[str, tuple[str, str]]:
    _validate_declared_length(
        response.content_length,
        maximum_bytes=WIKIDATA_LINKED_LABEL_RESPONSE_BYTES,
    )
    if (
        len(response.body) > WIKIDATA_LINKED_LABEL_RESPONSE_BYTES
        or response.status_code != 200
        or response.retry_after_present
        or (response.content_type or "").split(";", 1)[0].strip().lower()
        != "application/json"
    ):
        raise WikidataGameProfileProjectionError
    try:
        payload = json.loads(response.body.decode("utf-8", "strict"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise WikidataGameProfileProjectionError from exc
    if type(payload) is not dict or "error" in payload:
        raise WikidataGameProfileProjectionError
    return project_wikidata_linked_item_labels(
        payload,
        requested_qids,
        requested_language,
    )


def _replace_item_labels(
    values: tuple[WikidataItemValue, ...],
    labels: Mapping[str, tuple[str, str]],
) -> tuple[WikidataItemValue, ...]:
    return tuple(
        WikidataItemValue(
            qid=value.qid,
            entity_url=value.entity_url,
            label=labels[value.qid][0] if value.qid in labels else None,
            label_language=labels[value.qid][1] if value.qid in labels else None,
        )
        for value in values
    )


def _projection_with_linked_labels(
    projection: WikidataGameProfileProjectionV1,
    labels: Mapping[str, tuple[str, str]],
    limitations: tuple[WikidataProjectionLimitationEvent, ...],
) -> WikidataGameProfileProjectionV1:
    from game_market_intel.sources.wikidata_statement_context import label_contexts

    return replace(
        projection,
        statement_contexts=label_contexts(projection.statement_contexts, labels),
        instance_of=_replace_item_labels(projection.instance_of, labels),
        developers=_replace_item_labels(projection.developers, labels),
        publishers=_replace_item_labels(projection.publishers, labels),
        platforms=_replace_item_labels(projection.platforms, labels),
        genres=_replace_item_labels(projection.genres, labels),
        series=_replace_item_labels(projection.series, labels),
        game_modes=_replace_item_labels(projection.game_modes, labels),
        projection_limitations=tuple(event.canonical_dict() for event in limitations),
    )


def _canonical_projection_text(projection: WikidataGameProfileProjectionV1) -> str:
    return json.dumps(
        projection.canonical_dict(),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def _finalize_linked_item_projection(
    primary: ProjectedWikidataGameProfile,
    linked_qids: tuple[str, ...],
    requested_qids: tuple[str, ...],
    labels: Mapping[str, tuple[str, str]],
    stage_limitations: tuple[WikidataProjectionLimitationEvent, ...],
    *,
    stage_succeeded: bool,
    retrieved_at: datetime,
) -> ProjectedWikidataGameProfile:
    ordered_resolved = tuple(qid for qid in requested_qids if qid in labels)
    for retained_count in range(len(ordered_resolved), -1, -1):
        retained_qids = set(ordered_resolved[:retained_count])
        retained_labels = {
            qid: labels[qid] for qid in ordered_resolved if qid in retained_qids
        }
        events = [*primary.limitation_events, *stage_limitations]
        unresolved_count = sum(qid not in retained_labels for qid in linked_qids)
        if stage_succeeded and unresolved_count:
            events.append(
                WikidataProjectionLimitationEvent(
                    "linked_item_labels_unresolved",
                    f"{unresolved_count} of {len(linked_qids)} unique linked item "
                    "QIDs remain unresolved.",
                )
            )
        dropped_count = len(ordered_resolved) - retained_count
        if dropped_count:
            events.append(
                WikidataProjectionLimitationEvent(
                    "linked_item_labels_content_bound",
                    f"{dropped_count} safely resolved linked item labels were "
                    "omitted by the existing source content bound.",
                )
            )
        projection = _projection_with_linked_labels(
            primary.structured_projection,
            retained_labels,
            tuple(events),
        )
        content_text = _canonical_projection_text(projection)
        if (
            len(content_text.encode("utf-8", "strict"))
            <= WIKIDATA_GAME_PROFILE_CONTENT_BYTES
        ):
            return replace(
                primary,
                retrieved_at=retrieved_at,
                content_text=content_text,
                structured_projection=projection,
                limitation_events=tuple(events),
            )
    raise WikidataGameProfileProjectionError


def _json_payload(response: WikidataGameProfileHttpResponse) -> dict[str, Any]:
    _validate_declared_length(response.content_length)
    if len(response.body) > WIKIDATA_GAME_PROFILE_RESPONSE_BYTES:
        raise WikidataGameProfileSourceError(
            "source_response_invalid",
            "Wikidata returned an invalid bounded response.",
            502,
        )
    if response.status_code == 429 or (
        response.status_code != 200 and response.retry_after_present
    ):
        raise WikidataGameProfileSourceError(
            "source_rate_limited",
            "Wikidata asked this bounded exact-QID request to slow down. "
            "No retry was attempted.",
            429,
        )
    if response.status_code != 200:
        raise WikidataGameProfileSourceError(
            "source_upstream",
            "Wikidata could not complete the bounded exact-QID request. "
            "No retry was attempted.",
            503,
        )
    media_type = (response.content_type or "").split(";", 1)[0].strip().lower()
    if media_type != "application/json":
        raise WikidataGameProfileSourceError(
            "source_response_invalid",
            "Wikidata returned an invalid bounded response.",
            502,
        )
    try:
        payload = json.loads(response.body.decode("utf-8", "strict"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise WikidataGameProfileSourceError(
            "source_response_invalid",
            "Wikidata returned an invalid bounded response.",
            502,
        ) from exc
    if type(payload) is not dict:
        raise WikidataGameProfileSourceError(
            "source_response_invalid",
            "Wikidata returned an invalid bounded response.",
            502,
        )
    error = payload.get("error")
    if error is not None:
        code = error.get("code") if type(error) is dict else None
        if code in {"maxlag", "ratelimited"}:
            raise WikidataGameProfileSourceError(
                "source_rate_limited",
                "Wikidata asked this bounded exact-QID request to slow down. "
                "No retry was attempted.",
                429,
            )
        raise WikidataGameProfileSourceError(
            "source_upstream",
            "Wikidata could not complete the bounded exact-QID request. "
            "No retry was attempted.",
            503,
        )
    return cast(dict[str, Any], payload)


def _clock() -> datetime:
    return datetime.now(UTC)


_PROVISIONAL_RETRIEVED_AT = datetime(1970, 1, 1, tzinfo=UTC)


class WikidataGameProfileSourceService:
    """Acquire one exact-QID entity plus at most one same-source label batch."""

    def __init__(
        self,
        client: WikidataGameProfileClient,
        *,
        clock: Callable[[], datetime] = _clock,
        include_statement_contexts: bool = False,
    ) -> None:
        self._client = client
        self._clock = clock
        self._include_statement_contexts = include_statement_contexts

    async def acquire(
        self, qid: str, requested_language: str
    ) -> ProjectedWikidataGameProfile:
        _qid(qid)
        language = _language(requested_language)
        started_at = asyncio.get_running_loop().time()
        try:
            response = await asyncio.wait_for(
                self._client.get_entity(
                    qid,
                    language,
                    timeout_seconds=WIKIDATA_GAME_PROFILE_STAGE_TIMEOUT_SECONDS,
                ),
                timeout=WIKIDATA_GAME_PROFILE_PRIMARY_TIMEOUT_SECONDS,
            )
            payload = _json_payload(response)
            primary = project_wikidata_game_profile(
                payload,
                qid,
                language,
                retrieved_at=_PROVISIONAL_RETRIEVED_AT,
                include_statement_contexts=self._include_statement_contexts,
            )
        except (TimeoutError, WikidataGameProfileTransportTimeoutError):
            raise WikidataGameProfileSourceError(
                "source_timeout",
                "The bounded Wikidata exact-QID request timed out. "
                "No retry was attempted.",
                504,
            ) from None
        except WikidataGameProfileTransportUpstreamError:
            raise WikidataGameProfileSourceError(
                "source_upstream",
                "Wikidata could not complete the bounded exact-QID request. "
                "No retry was attempted.",
                503,
            ) from None
        except WikidataGameProfileTransportResponseInvalidError:
            raise WikidataGameProfileSourceError(
                "source_response_invalid",
                "Wikidata returned an invalid bounded response.",
                502,
            ) from None
        except WikidataGameProfileProjectionError:
            raise WikidataGameProfileSourceError(
                "source_response_invalid",
                "Wikidata returned an invalid bounded response.",
                502,
            ) from None

        linked_qids = collect_wikidata_linked_item_qids(primary.structured_projection)
        requested_qids = linked_qids[:WIKIDATA_LINKED_LABEL_QID_CAP]
        stage_limitations: list[WikidataProjectionLimitationEvent] = []
        if len(linked_qids) > len(requested_qids):
            stage_limitations.append(
                WikidataProjectionLimitationEvent(
                    "linked_item_labels_request_bound",
                    f"Requested linked-item labels for {len(requested_qids)} of "
                    f"{len(linked_qids)} unique QIDs.",
                )
            )

        labels: dict[str, tuple[str, str]] = {}
        stage_succeeded = True
        if requested_qids:
            remaining_seconds = WIKIDATA_GAME_PROFILE_OVERALL_TIMEOUT_SECONDS - (
                asyncio.get_running_loop().time() - started_at
            )
            try:
                if remaining_seconds <= 0:
                    raise TimeoutError
                label_response = await asyncio.wait_for(
                    self._client.get_linked_item_labels(
                        requested_qids,
                        language,
                        timeout_seconds=WIKIDATA_LINKED_LABEL_STAGE_TIMEOUT_SECONDS,
                    ),
                    timeout=min(
                        WIKIDATA_LINKED_LABEL_STAGE_TIMEOUT_SECONDS,
                        remaining_seconds,
                    ),
                )
                labels = _linked_label_payload(
                    label_response,
                    requested_qids,
                    language,
                )
            except asyncio.CancelledError:
                raise
            except Exception:
                stage_succeeded = False
                stage_limitations.append(
                    WikidataProjectionLimitationEvent(
                        "linked_item_labels_unavailable",
                        f"Linked-item labels were unavailable for "
                        f"{len(requested_qids)} requested QIDs.",
                    )
                )

        retrieved_at = self._clock()
        if retrieved_at.tzinfo is None or retrieved_at.utcoffset() is None:
            raise WikidataGameProfileSourceError(
                "source_response_invalid",
                "Wikidata returned an invalid bounded response.",
                502,
            )
        try:
            return _finalize_linked_item_projection(
                primary,
                linked_qids,
                requested_qids,
                labels,
                tuple(stage_limitations),
                stage_succeeded=stage_succeeded,
                retrieved_at=retrieved_at.astimezone(UTC),
            )
        except WikidataGameProfileProjectionError:
            raise WikidataGameProfileSourceError(
                "source_response_invalid",
                "Wikidata returned an invalid bounded response.",
                502,
            ) from None
