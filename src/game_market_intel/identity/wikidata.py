"""Bounded Wikidata identity orchestration and safe candidate projection."""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
import threading
import time
import unicodedata
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from datetime import date
from typing import Any, Literal
from urllib.parse import urlsplit

from pydantic import ValidationError

from game_market_intel.identity.models import normalize_bounded_text
from game_market_intel.identity.wikidata_models import (
    MAX_DESCRIPTION_BYTES,
    MAX_DESCRIPTION_SCALARS,
    MAX_FINAL_CANDIDATES,
    MAX_LIST_ITEMS,
    MAX_NOTE_BYTES,
    MAX_NOTE_SCALARS,
    MAX_PROJECTED_RESPONSE_BYTES,
    MAX_TITLE_BYTES,
    MAX_TITLE_SCALARS,
    MAX_URL_BYTES,
    MAX_URL_SCALARS,
    WikidataEntityClass,
    WikidataIdentityCandidate,
    WikidataIdentityErrorCategory,
    WikidataIdentityProvenance,
    WikidataIdentityResolveData,
    WikidataIdentityResolveRequest,
)
from game_market_intel.identity.wikidata_transport import (
    ENTITY_RESPONSE_BYTES,
    RELATED_LABEL_RESPONSE_BYTES,
    SEARCH_RESPONSE_BYTES,
    WikidataHttpResponse,
    WikidataIdentityClient,
    WikidataTransportResponseInvalidError,
    WikidataTransportTimeoutError,
    WikidataTransportUpstreamError,
)

SEARCH_TIMEOUT_SECONDS = 5.0
ENTITY_TIMEOUT_SECONDS = 7.0
RELATED_LABEL_TIMEOUT_SECONDS = 4.0
OVERALL_TIMEOUT_SECONDS = 16.0
MAX_SEARCH_ROWS = 10
MAX_RELATED_QIDS = 32

_QID_PATTERN = re.compile(r"^Q[1-9][0-9]*$")
_TIME_PATTERN = re.compile(
    r"^\+(?P<year>[0-9]+)-(?P<month>[0-9]{2})-(?P<day>[0-9]{2})T"
    r"[0-9]{2}:[0-9]{2}:[0-9]{2}Z$"
)
_SUPPORTED_CLASSES: dict[str, WikidataEntityClass] = {
    "Q7889": "video_game",
    "Q16070115": "video_game_compilation",
    "Q209163": "expansion",
    "Q1066707": "downloadable_content",
    "Q865493": "mod",
}
_CLASS_PRIORITY: tuple[WikidataEntityClass, ...] = (
    "downloadable_content",
    "expansion",
    "mod",
    "video_game_compilation",
    "video_game",
)
_RELATED_PROPERTIES = ("P178", "P123", "P400")
_MULTIPLE_CLASS_NOTE = (
    "Multiple supported Wikidata game classes were present; the most specific "
    "bounded class is displayed."
)
_MISSING_RELATED_LABEL_NOTE = (
    "Some related item labels were unavailable or omitted by the bounded lookup."
)
_DATE_OMISSION_NOTE = (
    "Some publication dates used an unsupported calendar or precision and were omitted."
)
_MULTIPLE_WEBSITE_NOTE = (
    "Multiple safe official website values were present; only the first is displayed."
)
_LIST_TRUNCATION_NOTE = (
    "Additional values were omitted to keep this identity projection bounded."
)
_GREGORIAN_CALENDARS = frozenset(
    {
        "http://www.wikidata.org/entity/Q1985727",
        "https://www.wikidata.org/entity/Q1985727",
    }
)


@dataclass(frozen=True)
class WikidataIdentityServiceWarning:
    category: Literal["identity_no_matches", "identity_partial"]
    message: str


@dataclass(frozen=True)
class WikidataIdentityServiceResult:
    data: WikidataIdentityResolveData
    warnings: tuple[WikidataIdentityServiceWarning, ...] = ()


@dataclass(frozen=True)
class WikidataIdentityServiceError(Exception):
    category: WikidataIdentityErrorCategory
    message: str
    status_code: int
    field: str | None = None


class WikidataProjectionError(Exception):
    """One candidate cannot be projected atomically under the frozen contract."""


class _UnsupportedEntity(Exception):
    """One entity lacks a directly supported game class."""


@dataclass(frozen=True)
class _ProjectedEntity:
    wikidata_id: str
    source_ordinal: int
    canonical_title: str
    alternative_titles: tuple[str, ...]
    description: str | None
    entity_class: WikidataEntityClass
    related_qids: Mapping[str, tuple[str, ...]]
    publication_dates: tuple[str, ...]
    official_website: str | None
    steam_app_ids: tuple[str, ...]
    ambiguity_notes: tuple[str, ...]


def _safe_text(value: Any, kind: Literal["title", "description", "url", "note"]) -> str:
    caps = {
        "title": (MAX_TITLE_SCALARS, MAX_TITLE_BYTES),
        "description": (MAX_DESCRIPTION_SCALARS, MAX_DESCRIPTION_BYTES),
        "url": (MAX_URL_SCALARS, MAX_URL_BYTES),
        "note": (MAX_NOTE_SCALARS, MAX_NOTE_BYTES),
    }
    maximum_scalars, maximum_bytes = caps[kind]
    try:
        return normalize_bounded_text(
            value,
            minimum_scalars=1,
            maximum_scalars=maximum_scalars,
            maximum_bytes=maximum_bytes,
        )
    except ValueError as exc:
        raise WikidataProjectionError from exc


def _qid(value: Any) -> str:
    if type(value) is not str or _QID_PATTERN.fullmatch(value) is None:
        raise WikidataProjectionError
    return value


def _mapping(value: Any) -> dict[str, Any]:
    if type(value) is not dict:
        raise WikidataProjectionError
    return value


def _stable_unique(values: list[str]) -> tuple[str, ...]:
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        if value in seen:
            continue
        seen.add(value)
        result.append(value)
    return tuple(result)


def _bounded(values: tuple[str, ...], notes: list[str]) -> tuple[str, ...]:
    if len(values) > MAX_LIST_ITEMS:
        if _LIST_TRUNCATION_NOTE not in notes:
            notes.append(_LIST_TRUNCATION_NOTE)
        return values[:MAX_LIST_ITEMS]
    return values


def _bounded_notes(values: tuple[str, ...]) -> tuple[str, ...]:
    if len(values) <= MAX_LIST_ITEMS:
        return values
    return (*values[: MAX_LIST_ITEMS - 1], _LIST_TRUNCATION_NOTE)


def _language_order(language: str) -> tuple[str, ...]:
    lower = language.lower()
    return (lower,) if lower == "en" else (lower, "en")


def _language_text(
    container: Any,
    language: str,
    *,
    kind: Literal["title", "description"],
) -> str | None:
    if container is None:
        return None
    values = _mapping(container)
    for language_key in _language_order(language):
        if language_key not in values:
            continue
        item = _mapping(values[language_key])
        if type(item.get("language")) is not str or type(item.get("value")) is not str:
            raise WikidataProjectionError
        if item["language"].lower() != language_key:
            raise WikidataProjectionError
        return _safe_text(item["value"], kind)
    return None


def _aliases(container: Any, language: str, notes: list[str]) -> tuple[str, ...]:
    if container is None:
        return ()
    values = _mapping(container)
    result: list[str] = []
    for language_key in _language_order(language):
        if language_key not in values:
            continue
        entries = values[language_key]
        if type(entries) is not list:
            raise WikidataProjectionError
        for raw in entries:
            item = _mapping(raw)
            if (
                type(item.get("language")) is not str
                or type(item.get("value")) is not str
            ):
                raise WikidataProjectionError
            if item["language"].lower() != language_key:
                raise WikidataProjectionError
            result.append(_safe_text(item["value"], "title"))
    return _bounded(_stable_unique(result), notes)


def _ordered_data_values(claims: dict[str, Any], property_id: str) -> tuple[Any, ...]:
    if property_id not in claims:
        return ()
    statements = claims[property_id]
    if type(statements) is not list:
        raise WikidataProjectionError
    preferred: list[Any] = []
    normal: list[Any] = []
    for raw_statement in statements:
        statement = _mapping(raw_statement)
        rank = statement.get("rank")
        if rank == "deprecated":
            continue
        if rank not in {"preferred", "normal"}:
            raise WikidataProjectionError
        snak = _mapping(statement.get("mainsnak"))
        snaktype = snak.get("snaktype")
        if snaktype in {"novalue", "somevalue"}:
            continue
        if snaktype != "value":
            raise WikidataProjectionError
        datavalue = _mapping(snak.get("datavalue"))
        target = preferred if rank == "preferred" else normal
        target.append(datavalue)
    return tuple((*preferred, *normal))


def _item_qid(datavalue: Any) -> str:
    item = _mapping(datavalue)
    if item.get("type") != "wikibase-entityid":
        raise WikidataProjectionError
    value = _mapping(item.get("value"))
    if value.get("entity-type") != "item":
        raise WikidataProjectionError
    qid = _qid(value.get("id"))
    if "numeric-id" in value:
        numeric_id = value["numeric-id"]
        if type(numeric_id) is not int or numeric_id < 1 or qid != f"Q{numeric_id}":
            raise WikidataProjectionError
    return qid


def _string_value(datavalue: Any) -> str:
    item = _mapping(datavalue)
    if item.get("type") != "string" or type(item.get("value")) is not str:
        raise WikidataProjectionError
    value: str = item["value"]
    return value


def _item_values(claims: dict[str, Any], property_id: str) -> tuple[str, ...]:
    return _stable_unique(
        [_item_qid(value) for value in _ordered_data_values(claims, property_id)]
    )


def _entity_class(claims: dict[str, Any], notes: list[str]) -> WikidataEntityClass:
    class_qids = _item_values(claims, "P31")
    recognized = tuple(
        _SUPPORTED_CLASSES[qid] for qid in class_qids if qid in _SUPPORTED_CLASSES
    )
    if not recognized:
        raise _UnsupportedEntity
    unique = tuple(dict.fromkeys(recognized))
    if len(unique) > 1:
        notes.append(_MULTIPLE_CLASS_NOTE)
    for entity_class in _CLASS_PRIORITY:
        if entity_class in unique:
            return entity_class
    raise _UnsupportedEntity


def _publication_date(datavalue: Any, notes: list[str]) -> str | None:
    item = _mapping(datavalue)
    if item.get("type") != "time":
        raise WikidataProjectionError
    value = _mapping(item.get("value"))
    raw_time = value.get("time")
    precision = value.get("precision")
    calendar = value.get("calendarmodel")
    if (
        type(raw_time) is not str
        or type(precision) is not int
        or type(calendar) is not str
    ):
        raise WikidataProjectionError
    match = _TIME_PATTERN.fullmatch(raw_time)
    if match is None:
        raise WikidataProjectionError
    year = int(match.group("year"), 10)
    month = int(match.group("month"), 10)
    day = int(match.group("day"), 10)
    if not 1 <= year <= 9999:
        raise WikidataProjectionError
    if calendar not in _GREGORIAN_CALENDARS or precision not in {9, 10, 11}:
        if _DATE_OMISSION_NOTE not in notes:
            notes.append(_DATE_OMISSION_NOTE)
        return None
    try:
        date(year, month if precision >= 10 else 1, day if precision >= 11 else 1)
    except ValueError as exc:
        raise WikidataProjectionError from exc
    if precision == 9:
        return f"{year:04d}"
    if precision == 10:
        return f"{year:04d}-{month:02d}"
    return f"{year:04d}-{month:02d}-{day:02d}"


def _publication_dates(claims: dict[str, Any], notes: list[str]) -> tuple[str, ...]:
    values: list[str] = []
    for datavalue in _ordered_data_values(claims, "P577"):
        projected = _publication_date(datavalue, notes)
        if projected is not None:
            values.append(projected)
    return _bounded(_stable_unique(values), notes)


def _safe_url(value: str) -> str:
    normalized = _safe_text(value, "url")
    parsed = urlsplit(normalized)
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
    ):
        raise WikidataProjectionError
    try:
        port = parsed.port
    except ValueError as exc:
        raise WikidataProjectionError from exc
    if port not in {None, 80, 443}:
        raise WikidataProjectionError
    return normalized


def _official_website(claims: dict[str, Any], notes: list[str]) -> str | None:
    values = tuple(
        _safe_url(_string_value(value))
        for value in _ordered_data_values(claims, "P856")
    )
    unique = _stable_unique(list(values))
    if len(unique) > 1:
        notes.append(_MULTIPLE_WEBSITE_NOTE)
    return unique[0] if unique else None


def _steam_app_ids(claims: dict[str, Any], notes: list[str]) -> tuple[str, ...]:
    values: list[str] = []
    for datavalue in _ordered_data_values(claims, "P1733"):
        raw = _string_value(datavalue)
        if not raw.isascii() or not raw.isdecimal():
            raise WikidataProjectionError
        numeric = int(raw, 10)
        if not 1 <= numeric <= 0xFFFFFFFF:
            raise WikidataProjectionError
        values.append(str(numeric))
    return _bounded(_stable_unique(values), notes)


def _project_entity(
    raw: Any,
    qid: str,
    source_ordinal: int,
    language: str,
) -> _ProjectedEntity:
    entity = _mapping(raw)
    if "id" in entity and _qid(entity["id"]) != qid:
        raise WikidataProjectionError
    if "type" in entity and entity["type"] != "item":
        raise WikidataProjectionError
    notes: list[str] = []
    canonical_title = _language_text(entity.get("labels"), language, kind="title")
    if canonical_title is None:
        raise WikidataProjectionError
    aliases = tuple(
        value
        for value in _aliases(entity.get("aliases"), language, notes)
        if value != canonical_title
    )
    description = _language_text(
        entity.get("descriptions"), language, kind="description"
    )
    claims = _mapping(entity.get("claims"))
    entity_class = _entity_class(claims, notes)
    related_qids = {
        property_id: _item_values(claims, property_id)
        for property_id in _RELATED_PROPERTIES
    }
    return _ProjectedEntity(
        wikidata_id=qid,
        source_ordinal=source_ordinal,
        canonical_title=canonical_title,
        alternative_titles=aliases,
        description=description,
        entity_class=entity_class,
        related_qids=related_qids,
        publication_dates=_publication_dates(claims, notes),
        official_website=_official_website(claims, notes),
        steam_app_ids=_steam_app_ids(claims, notes),
        ambiguity_notes=_bounded_notes(_stable_unique(notes)),
    )


def _candidate_id(
    request: WikidataIdentityResolveRequest, entity: _ProjectedEntity
) -> str:
    payload = "\n".join(
        (
            "wikidata",
            request.game_name,
            request.language,
            str(entity.source_ordinal),
            entity.wikidata_id,
        )
    )
    return f"wdc-{hashlib.sha256(payload.encode('utf-8')).hexdigest()[:12]}"


def _match_value(value: str) -> str:
    return unicodedata.normalize("NFC", value).casefold()


def _candidate_sort_key(
    entity: _ProjectedEntity, request: WikidataIdentityResolveRequest
) -> tuple[int, int, int, int]:
    query = _match_value(request.game_name)
    canonical_match = _match_value(entity.canonical_title) == query
    alias_match = any(
        _match_value(alias) == query for alias in entity.alternative_titles
    )
    return (
        0 if canonical_match else 1,
        0 if alias_match else 1,
        entity.source_ordinal,
        int(entity.wikidata_id[1:]),
    )


def _match_reasons(
    entity: _ProjectedEntity, request: WikidataIdentityResolveRequest
) -> tuple[str, ...]:
    query = _match_value(request.game_name)
    reasons: list[str] = []
    if _match_value(entity.canonical_title) == query:
        reasons.append("Exact canonical-title match")
    elif any(_match_value(alias) == query for alias in entity.alternative_titles):
        reasons.append("Exact alternative-title match")
    reasons.append("Wikidata search result")
    return tuple(reasons)


def _validate_response_bytes(response: WikidataHttpResponse, cap: int) -> None:
    if response.content_length is not None:
        try:
            declared = int(response.content_length, 10)
        except ValueError as exc:
            raise WikidataIdentityServiceError(
                "identity_response_invalid",
                "Wikidata returned an invalid bounded response.",
                502,
            ) from exc
        if declared < 0 or declared > cap:
            raise WikidataIdentityServiceError(
                "identity_response_invalid",
                "Wikidata returned an invalid bounded response.",
                502,
            )
    if len(response.body) > cap:
        raise WikidataIdentityServiceError(
            "identity_response_invalid",
            "Wikidata returned an invalid bounded response.",
            502,
        )


def _json_payload(response: WikidataHttpResponse, cap: int) -> dict[str, Any]:
    _validate_response_bytes(response, cap)
    if response.status_code == 429 or (
        response.status_code != 200 and response.retry_after_present
    ):
        raise WikidataIdentityServiceError(
            "identity_rate_limited",
            (
                "Wikidata asked this bounded lookup to slow down. No retry was "
                "attempted; try the explicit lookup again later."
            ),
            429,
        )
    if response.status_code != 200:
        raise WikidataIdentityServiceError(
            "identity_upstream",
            (
                "Wikidata could not complete the bounded identity lookup. "
                "No retry was attempted."
            ),
            503,
        )
    media_type = (response.content_type or "").split(";", maxsplit=1)[0].strip().lower()
    if media_type != "application/json":
        raise WikidataIdentityServiceError(
            "identity_response_invalid",
            "Wikidata returned an invalid bounded response.",
            502,
        )
    try:
        payload = json.loads(response.body.decode("utf-8", "strict"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise WikidataIdentityServiceError(
            "identity_response_invalid",
            "Wikidata returned an invalid bounded response.",
            502,
        ) from exc
    if type(payload) is not dict:
        raise WikidataIdentityServiceError(
            "identity_response_invalid",
            "Wikidata returned an invalid bounded response.",
            502,
        )
    if "error" in payload:
        error = payload["error"]
        code = error.get("code") if type(error) is dict else None
        if code in {"ratelimited", "maxlag"}:
            raise WikidataIdentityServiceError(
                "identity_rate_limited",
                (
                    "Wikidata asked this bounded lookup to slow down. No retry was "
                    "attempted; try the explicit lookup again later."
                ),
                429,
            )
        raise WikidataIdentityServiceError(
            "identity_upstream",
            (
                "Wikidata could not complete the bounded identity lookup. "
                "No retry was attempted."
            ),
            503,
        )
    return payload


def _search_qids(payload: dict[str, Any]) -> tuple[tuple[tuple[str, int], ...], int]:
    rows = payload.get("search")
    if type(rows) is not list or len(rows) > MAX_SEARCH_ROWS:
        raise WikidataIdentityServiceError(
            "identity_response_invalid",
            "Wikidata returned an invalid bounded search response.",
            502,
        )
    result: list[tuple[str, int]] = []
    seen: set[str] = set()
    omitted = 0
    for ordinal, raw in enumerate(rows):
        if type(raw) is not dict or type(raw.get("id")) is not str:
            omitted += 1
            continue
        qid = raw["id"]
        if _QID_PATTERN.fullmatch(qid) is None:
            omitted += 1
            continue
        if qid in seen:
            continue
        seen.add(qid)
        result.append((qid, ordinal))
    return tuple(result), omitted


def _entities(payload: dict[str, Any], stage: str) -> dict[str, Any]:
    entities = payload.get("entities")
    if type(entities) is not dict:
        raise WikidataIdentityServiceError(
            "identity_response_invalid",
            f"Wikidata returned an invalid bounded {stage} response.",
            502,
        )
    return entities


def _related_qids(entities: list[_ProjectedEntity]) -> tuple[tuple[str, ...], int]:
    result: list[str] = []
    seen: set[str] = set()
    omitted = 0
    for entity in entities:
        for property_id in _RELATED_PROPERTIES:
            for qid in entity.related_qids[property_id]:
                if qid in seen:
                    continue
                seen.add(qid)
                if len(result) < MAX_RELATED_QIDS:
                    result.append(qid)
                else:
                    omitted += 1
    return tuple(result), omitted


def _related_labels(
    payload: dict[str, Any], qids: tuple[str, ...], language: str
) -> dict[str, str | None]:
    entities = _entities(payload, "related-label")
    result: dict[str, str | None] = {}
    for qid in qids:
        raw = entities.get(qid)
        if raw is None:
            result[qid] = None
            continue
        try:
            entity = _mapping(raw)
            if "id" in entity and _qid(entity["id"]) != qid:
                raise WikidataProjectionError
            result[qid] = _language_text(entity.get("labels"), language, kind="title")
        except WikidataProjectionError as exc:
            raise WikidataIdentityServiceError(
                "identity_response_invalid",
                "Wikidata returned an invalid bounded related-label response.",
                502,
            ) from exc
    return result


class WikidataIdentityService:
    """Own one explicit, serial, request-scoped Wikidata identity lookup."""

    def __init__(
        self,
        client: WikidataIdentityClient,
        *,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._client = client
        self._clock = clock
        self._active_guard = threading.Lock()

    def _remaining_timeout(self, deadline: float, stage_cap: float) -> float:
        remaining = deadline - self._clock()
        if remaining <= 0:
            raise WikidataIdentityServiceError(
                "identity_timeout",
                "The bounded Wikidata identity lookup exceeded its overall deadline.",
                503,
            )
        return min(stage_cap, remaining)

    async def _call_stage(
        self,
        factory: Callable[[float], Awaitable[WikidataHttpResponse]],
        *,
        deadline: float,
        stage_cap: float,
    ) -> WikidataHttpResponse:
        timeout_seconds = self._remaining_timeout(deadline, stage_cap)
        try:
            return await asyncio.wait_for(
                factory(timeout_seconds), timeout=timeout_seconds
            )
        except TimeoutError as exc:
            raise WikidataTransportTimeoutError from exc

    async def _bounded_call(
        self,
        factory: Callable[[float], Awaitable[WikidataHttpResponse]],
        *,
        deadline: float,
        stage_cap: float,
    ) -> WikidataHttpResponse:
        try:
            return await self._call_stage(
                factory,
                deadline=deadline,
                stage_cap=stage_cap,
            )
        except WikidataTransportTimeoutError as exc:
            raise WikidataIdentityServiceError(
                "identity_timeout",
                (
                    "The bounded Wikidata identity lookup timed out. "
                    "No retry was attempted."
                ),
                503,
            ) from exc
        except WikidataTransportResponseInvalidError as exc:
            raise WikidataIdentityServiceError(
                "identity_response_invalid",
                "Wikidata returned an invalid bounded response.",
                502,
            ) from exc
        except WikidataTransportUpstreamError as exc:
            raise WikidataIdentityServiceError(
                "identity_upstream",
                (
                    "Wikidata could not complete the bounded identity lookup. "
                    "No retry was attempted."
                ),
                503,
            ) from exc
        except WikidataIdentityServiceError:
            raise
        except Exception as exc:
            raise WikidataIdentityServiceError(
                "identity_upstream",
                (
                    "Wikidata could not complete the bounded identity lookup. "
                    "No retry was attempted."
                ),
                503,
            ) from exc

    async def resolve(
        self, request: WikidataIdentityResolveRequest
    ) -> WikidataIdentityServiceResult:
        if not self._active_guard.acquire(blocking=False):
            raise WikidataIdentityServiceError(
                "identity_busy",
                (
                    "Another Wikidata identity lookup is active. Wait for it to "
                    "finish or cancel it."
                ),
                409,
            )
        try:
            return await self._resolve(request)
        finally:
            self._active_guard.release()

    async def _resolve(
        self, request: WikidataIdentityResolveRequest
    ) -> WikidataIdentityServiceResult:
        deadline = self._clock() + OVERALL_TIMEOUT_SECONDS
        upstream_language = request.language.lower()
        search_response = await self._bounded_call(
            lambda timeout: self._client.search_entities(
                request.game_name,
                upstream_language,
                timeout_seconds=timeout,
            ),
            deadline=deadline,
            stage_cap=SEARCH_TIMEOUT_SECONDS,
        )
        search_payload = _json_payload(search_response, SEARCH_RESPONSE_BYTES)
        qid_rows, partial_count = _search_qids(search_payload)
        if not qid_rows:
            data = WikidataIdentityResolveData(
                requested_language=request.language,
                candidates=(),
            )
            warnings: list[WikidataIdentityServiceWarning] = [
                WikidataIdentityServiceWarning(
                    "identity_no_matches",
                    "Wikidata returned no supported matching game identities.",
                )
            ]
            if partial_count:
                warnings.append(
                    WikidataIdentityServiceWarning(
                        "identity_partial",
                        (
                            f"{partial_count} Wikidata search result rows were "
                            "omitted safely."
                        ),
                    )
                )
            return WikidataIdentityServiceResult(data=data, warnings=tuple(warnings))

        qids = tuple(qid for qid, _ in qid_rows)
        entity_response = await self._bounded_call(
            lambda timeout: self._client.get_entities(
                qids,
                upstream_language,
                timeout_seconds=timeout,
            ),
            deadline=deadline,
            stage_cap=ENTITY_TIMEOUT_SECONDS,
        )
        entity_payload = _json_payload(entity_response, ENTITY_RESPONSE_BYTES)
        raw_entities = _entities(entity_payload, "entity")
        projected: list[_ProjectedEntity] = []
        for qid, source_ordinal in qid_rows:
            if qid not in raw_entities:
                partial_count += 1
                continue
            try:
                projected.append(
                    _project_entity(
                        raw_entities[qid],
                        qid,
                        source_ordinal,
                        upstream_language,
                    )
                )
            except (_UnsupportedEntity, WikidataProjectionError):
                partial_count += 1

        related_qids, related_overflow = _related_qids(projected)
        partial_count += related_overflow
        related_labels: dict[str, str | None] = {}
        if related_qids:
            label_response = await self._bounded_call(
                lambda timeout: self._client.get_related_labels(
                    related_qids,
                    upstream_language,
                    timeout_seconds=timeout,
                ),
                deadline=deadline,
                stage_cap=RELATED_LABEL_TIMEOUT_SECONDS,
            )
            label_payload = _json_payload(label_response, RELATED_LABEL_RESPONSE_BYTES)
            related_labels = _related_labels(
                label_payload,
                related_qids,
                upstream_language,
            )

        projected.sort(key=lambda entity: _candidate_sort_key(entity, request))
        if len(projected) > MAX_FINAL_CANDIDATES:
            partial_count += len(projected) - MAX_FINAL_CANDIDATES
        candidates: list[WikidataIdentityCandidate] = []
        requested_related = set(related_qids)
        for entity in projected[:MAX_FINAL_CANDIDATES]:
            notes = list(entity.ambiguity_notes)
            resolved: dict[str, tuple[str, ...]] = {}
            for property_id in _RELATED_PROPERTIES:
                names: list[str] = []
                missing = False
                for qid in entity.related_qids[property_id]:
                    if qid not in requested_related:
                        missing = True
                        continue
                    label = related_labels.get(qid)
                    if label is None:
                        missing = True
                        partial_count += 1
                        continue
                    names.append(label)
                if missing and _MISSING_RELATED_LABEL_NOTE not in notes:
                    notes.append(_MISSING_RELATED_LABEL_NOTE)
                resolved[property_id] = _bounded(_stable_unique(names), notes)
            try:
                candidates.append(
                    WikidataIdentityCandidate(
                        candidate_id=_candidate_id(request, entity),
                        wikidata_id=entity.wikidata_id,
                        canonical_title=entity.canonical_title,
                        alternative_titles=entity.alternative_titles,
                        description=entity.description,
                        entity_class=entity.entity_class,
                        developer_names=resolved["P178"],
                        publisher_names=resolved["P123"],
                        platforms=resolved["P400"],
                        publication_dates=entity.publication_dates,
                        official_website=entity.official_website,
                        steam_app_ids=entity.steam_app_ids,
                        match_reasons=_match_reasons(entity, request),
                        ambiguity_notes=_bounded_notes(_stable_unique(notes)),
                        identity_provenance=WikidataIdentityProvenance(
                            wikidata_id=entity.wikidata_id,
                            entity_url=(
                                f"https://www.wikidata.org/wiki/{entity.wikidata_id}"
                            ),
                        ),
                    )
                )
            except (ValidationError, UnicodeError, ValueError):
                partial_count += 1

        try:
            data = WikidataIdentityResolveData(
                requested_language=request.language,
                candidates=tuple(candidates),
            )
            if (
                len(data.model_dump_json().encode("utf-8", "strict"))
                > MAX_PROJECTED_RESPONSE_BYTES
            ):
                raise ValueError
        except (ValidationError, UnicodeError, ValueError) as exc:
            raise WikidataIdentityServiceError(
                "identity_response_invalid",
                (
                    "The projected Wikidata identity response exceeded its "
                    "bounded contract."
                ),
                502,
            ) from exc

        warnings = []
        if not data.candidates:
            warnings.append(
                WikidataIdentityServiceWarning(
                    "identity_no_matches",
                    "Wikidata returned no supported matching game identities.",
                )
            )
        if partial_count:
            warnings.append(
                WikidataIdentityServiceWarning(
                    "identity_partial",
                    (
                        f"{partial_count} Wikidata search results or related labels "
                        "were omitted safely."
                    ),
                )
            )
        return WikidataIdentityServiceResult(data=data, warnings=tuple(warnings))
