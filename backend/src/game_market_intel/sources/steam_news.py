"""Bounded official Steam News source-candidate intake."""

from __future__ import annotations

import asyncio
import json
import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Annotated, Any, Literal, Protocol
from urllib.parse import urlsplit

import httpx
from pydantic import BaseModel, ConfigDict, Field, model_validator

STEAM_NEWS_URL = "https://api.steampowered.com/ISteamNews/GetNewsForApp/v2/"
STEAM_NEWS_PATH = "/ISteamNews/GetNewsForApp/v2/"
STEAM_NEWS_CONTRACT = "steam_news_candidate_v1"
STEAM_NEWS_FAMILY = "official_steam_news"
STEAM_NEWS_COLLECTION_METHOD = "official_public_api"
STEAM_NEWS_COUNT = 5
STEAM_NEWS_MAXLENGTH = 1200
MAX_APP_IDS = 5
MAX_RESPONSE_BYTES = 65_536
MAX_CANDIDATES = 25
PER_APP_TIMEOUT_SECONDS = 5.0
OVERALL_TIMEOUT_SECONDS = 15.0
MAX_CONCURRENCY = 2
UINT32_MAX = 4_294_967_295
MAX_TIMESTAMP = 4_102_444_800
_SOURCE_EXCERPT_RECEIVE_CAP = (2_048, 8_192)

_SOURCE_FIELD_CAPS = {
    "news_gid": (128, 512),
    "title": (300, 1_200),
    "source_url": (2_048, 8_192),
    "feed_label": (128, 512),
    "feed_name": (128, 512),
    "source_excerpt": (1_200, 4_800),
    "tag": (64, 256),
}
MAX_TAGS = 16
MAX_TAG_SCALARS = 512
MAX_TAG_BYTES = 2_048

SourceErrorCategory = Literal[
    "source_input",
    "source_timeout",
    "source_rate_limited",
    "source_upstream",
    "source_response_invalid",
]


class SteamNewsFetchRequest(BaseModel):
    """Exact local request body for the bounded Steam News operation."""

    model_config = ConfigDict(extra="forbid", strict=True)

    app_ids: list[Annotated[int, Field(strict=True, ge=1, le=UINT32_MAX)]] = Field(
        min_length=1, max_length=MAX_APP_IDS
    )

    @model_validator(mode="after")
    def require_unique_app_ids(self) -> SteamNewsFetchRequest:
        if len(set(self.app_ids)) != len(self.app_ids):
            raise ValueError("app_ids must be unique")
        return self


@dataclass(frozen=True)
class SteamNewsHttpResponse:
    """Bounded response metadata and bytes returned by a Steam-specific client."""

    status_code: int
    content_type: str | None
    content_length: str | None
    body: bytes


class SteamNewsClient(Protocol):
    """Narrow injectable protocol for the single approved Steam News method."""

    async def fetch_news(self, app_id: int) -> SteamNewsHttpResponse:
        """Fetch one bounded official Steam News response for an AppID."""


class SteamNewsTimeoutError(Exception):
    """The bounded upstream request exceeded its timeout."""


class SteamNewsUpstreamError(Exception):
    """The bounded upstream request could not reach Steam safely."""


class SteamNewsResponseInvalidError(Exception):
    """The upstream response violated the frozen local contract."""


class HttpxSteamNewsClient:
    """Production transport for the one allowlisted public Steam News method."""

    async def fetch_news(self, app_id: int) -> SteamNewsHttpResponse:
        params: list[tuple[str, str | int | float | bool | None]] = [
            ("appid", str(app_id)),
            ("count", str(STEAM_NEWS_COUNT)),
            ("maxlength", str(STEAM_NEWS_MAXLENGTH)),
        ]
        try:
            async with httpx.AsyncClient(
                follow_redirects=False,
                trust_env=False,
                timeout=httpx.Timeout(PER_APP_TIMEOUT_SECONDS),
                headers={"Accept": "application/json"},
            ) as client:
                async with client.stream(
                    "GET",
                    STEAM_NEWS_URL,
                    params=params,
                ) as response:
                    content_type = response.headers.get("Content-Type")
                    content_length = response.headers.get("Content-Length")
                    if response.status_code != 200:
                        return SteamNewsHttpResponse(
                            status_code=response.status_code,
                            content_type=content_type,
                            content_length=content_length,
                            body=b"",
                        )
                    _validate_declared_length(content_length)
                    chunks: list[bytes] = []
                    received = 0
                    async for chunk in response.aiter_bytes():
                        received += len(chunk)
                        if received > MAX_RESPONSE_BYTES:
                            raise SteamNewsResponseInvalidError
                        chunks.append(chunk)
                    return SteamNewsHttpResponse(
                        status_code=response.status_code,
                        content_type=content_type,
                        content_length=content_length,
                        body=b"".join(chunks),
                    )
        except SteamNewsResponseInvalidError:
            raise
        except httpx.TimeoutException as exc:
            raise SteamNewsTimeoutError from exc
        except httpx.HTTPError as exc:
            raise SteamNewsUpstreamError from exc


@dataclass(frozen=True)
class SteamNewsCandidate:
    candidate_id: str
    app_id: int
    news_gid: str
    title: str
    source_url: str
    is_external_url: bool
    feed_label: str
    feed_name: str
    published_at_unix: int
    published_at_utc: str
    fetched_at_utc: str
    source_excerpt: str
    tags: tuple[str, ...]

    def to_data(self) -> dict[str, Any]:
        return {
            "candidate_id": self.candidate_id,
            "source_contract": STEAM_NEWS_CONTRACT,
            "source_family": STEAM_NEWS_FAMILY,
            "collection_method": STEAM_NEWS_COLLECTION_METHOD,
            "app_id": self.app_id,
            "news_gid": self.news_gid,
            "title": self.title,
            "source_url": self.source_url,
            "is_external_url": self.is_external_url,
            "feed_label": self.feed_label,
            "feed_name": self.feed_name,
            "published_at_unix": self.published_at_unix,
            "published_at_utc": self.published_at_utc,
            "fetched_at_utc": self.fetched_at_utc,
            "source_excerpt": self.source_excerpt,
            "tags": list(self.tags),
        }


@dataclass(frozen=True)
class SteamNewsIssue:
    category: str
    message: str
    field: str | None = None


@dataclass(frozen=True)
class SteamNewsAppResult:
    app_id: int
    candidates: tuple[SteamNewsCandidate, ...]
    mismatched_item_count: int = 0
    truncated_excerpt_count: int = 0

    def to_data(self) -> dict[str, Any]:
        payload = [candidate.to_data() for candidate in self.candidates]
        return {
            "app_id": self.app_id,
            "candidate_count": len(payload),
            "candidates": payload,
        }


@dataclass(frozen=True)
class SteamNewsOperationResult:
    data: dict[str, Any] | None
    warnings: tuple[SteamNewsIssue, ...]
    errors: tuple[SteamNewsIssue, ...]
    status_code: int


@dataclass(frozen=True)
class _IndexedResult:
    index: int
    app_result: SteamNewsAppResult | None = None
    warning: SteamNewsIssue | None = None
    error: SteamNewsIssue | None = None


def _validate_declared_length(content_length: str | None) -> None:
    if content_length is None:
        return
    try:
        declared = int(content_length, 10)
    except ValueError as exc:
        raise SteamNewsResponseInvalidError from exc
    if declared < 0 or declared > MAX_RESPONSE_BYTES:
        raise SteamNewsResponseInvalidError


def _contains_surrogate(value: str) -> bool:
    return any(0xD800 <= ord(character) <= 0xDFFF for character in value)


def _validate_bounded_text(
    value: Any,
    *,
    field: str,
    single_line: bool,
    require_non_empty: bool,
    caps: tuple[int, int] | None = None,
) -> str:
    if type(value) is not str:
        raise SteamNewsResponseInvalidError
    normalized = value.replace("\r\n", "\n").replace("\r", "\n")
    normalized = normalized.strip()
    if require_non_empty and not normalized:
        raise SteamNewsResponseInvalidError
    if _contains_surrogate(normalized) or "\x00" in normalized:
        raise SteamNewsResponseInvalidError
    for character in normalized:
        codepoint = ord(character)
        if single_line and (codepoint <= 0x1F or codepoint == 0x7F):
            raise SteamNewsResponseInvalidError
        if (
            not single_line
            and codepoint not in {0x09, 0x0A, 0x0D}
            and (codepoint <= 0x1F or codepoint == 0x7F)
        ):
            raise SteamNewsResponseInvalidError
    scalar_cap, byte_cap = caps or _SOURCE_FIELD_CAPS[field]
    if len(normalized) > scalar_cap:
        raise SteamNewsResponseInvalidError
    try:
        byte_length = len(normalized.encode("utf-8", "strict"))
    except UnicodeEncodeError as exc:
        raise SteamNewsResponseInvalidError from exc
    if byte_length > byte_cap:
        raise SteamNewsResponseInvalidError
    return normalized


def _validate_and_project_source_excerpt(value: Any) -> tuple[str, bool]:
    normalized = _validate_bounded_text(
        value,
        field="source_excerpt",
        single_line=False,
        require_non_empty=False,
        caps=_SOURCE_EXCERPT_RECEIVE_CAP,
    )
    scalar_cap, byte_cap = _SOURCE_FIELD_CAPS["source_excerpt"]
    projected: list[str] = []
    projected_bytes = 0
    for character in normalized:
        encoded_length = len(character.encode("utf-8"))
        if len(projected) >= scalar_cap or projected_bytes + encoded_length > byte_cap:
            break
        projected.append(character)
        projected_bytes += encoded_length
    return "".join(projected), len(projected) < len(normalized)


def _validate_source_url(value: Any) -> str:
    normalized = _validate_bounded_text(
        value,
        field="source_url",
        single_line=True,
        require_non_empty=True,
    )
    try:
        parsed = urlsplit(normalized)
        port = parsed.port
    except ValueError as exc:
        raise SteamNewsResponseInvalidError from exc
    if (
        parsed.scheme.lower() not in {"http", "https"}
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or port not in {None, 80, 443}
    ):
        raise SteamNewsResponseInvalidError
    return normalized


def _validate_tags(value: Any) -> tuple[str, ...]:
    if value is None:
        return ()
    if type(value) is not list or len(value) > MAX_TAGS:
        raise SteamNewsResponseInvalidError
    tags = tuple(
        _validate_bounded_text(
            tag,
            field="tag",
            single_line=True,
            require_non_empty=True,
        )
        for tag in value
    )
    if sum(len(tag) for tag in tags) > MAX_TAG_SCALARS:
        raise SteamNewsResponseInvalidError
    if sum(len(tag.encode("utf-8")) for tag in tags) > MAX_TAG_BYTES:
        raise SteamNewsResponseInvalidError
    return tags


def _strict_integer(value: Any, *, minimum: int, maximum: int) -> int:
    if type(value) is not int or not minimum <= value <= maximum:
        raise SteamNewsResponseInvalidError
    return value


def _utc_timestamp(value: int) -> str:
    return datetime.fromtimestamp(value, tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _operation_timestamp(clock: Callable[[], datetime]) -> str:
    value = clock()
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Steam News clock must return an aware datetime.")
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _validate_news_item(
    item: Any,
    *,
    app_id: int,
    ordinal: int,
    fetched_at_utc: str,
) -> tuple[SteamNewsCandidate, bool]:
    if type(item) is not dict:
        raise SteamNewsResponseInvalidError
    required = {
        "gid",
        "title",
        "url",
        "is_external_url",
        "contents",
        "feedlabel",
        "feedname",
        "date",
        "appid",
    }
    if not required.issubset(item):
        raise SteamNewsResponseInvalidError
    item_app_id = _strict_integer(item["appid"], minimum=1, maximum=UINT32_MAX)
    if item_app_id != app_id or type(item["is_external_url"]) is not bool:
        raise SteamNewsResponseInvalidError
    published_at = _strict_integer(item["date"], minimum=0, maximum=MAX_TIMESTAMP)
    source_excerpt, excerpt_was_truncated = _validate_and_project_source_excerpt(
        item["contents"]
    )
    candidate = SteamNewsCandidate(
        candidate_id=f"steam-news-{app_id}-{ordinal}",
        app_id=app_id,
        news_gid=_validate_bounded_text(
            item["gid"], field="news_gid", single_line=True, require_non_empty=True
        ),
        title=_validate_bounded_text(
            item["title"], field="title", single_line=True, require_non_empty=True
        ),
        source_url=_validate_source_url(item["url"]),
        is_external_url=item["is_external_url"],
        feed_label=_validate_bounded_text(
            item["feedlabel"],
            field="feed_label",
            single_line=True,
            require_non_empty=True,
        ),
        feed_name=_validate_bounded_text(
            item["feedname"],
            field="feed_name",
            single_line=True,
            require_non_empty=True,
        ),
        published_at_unix=published_at,
        published_at_utc=_utc_timestamp(published_at),
        fetched_at_utc=fetched_at_utc,
        source_excerpt=source_excerpt,
        tags=_validate_tags(item.get("tags")),
    )
    return candidate, excerpt_was_truncated


def validate_steam_news_response(
    response: SteamNewsHttpResponse,
    *,
    app_id: int,
    fetched_at_utc: str,
) -> SteamNewsAppResult:
    """Validate one upstream response atomically and discard unexpected fields."""

    _validate_declared_length(response.content_length)
    if len(response.body) > MAX_RESPONSE_BYTES:
        raise SteamNewsResponseInvalidError
    mime_type = (response.content_type or "").split(";", maxsplit=1)[0].strip().lower()
    if mime_type != "application/json":
        raise SteamNewsResponseInvalidError
    try:
        decoded = response.body.decode("utf-8", "strict")
        payload = json.loads(decoded)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SteamNewsResponseInvalidError from exc
    if type(payload) is not dict or type(payload.get("appnews")) is not dict:
        raise SteamNewsResponseInvalidError
    appnews: Mapping[str, Any] = payload["appnews"]
    envelope_app_id = _strict_integer(
        appnews.get("appid"), minimum=1, maximum=UINT32_MAX
    )
    newsitems = appnews.get("newsitems")
    if envelope_app_id != app_id or type(newsitems) is not list:
        raise SteamNewsResponseInvalidError
    if len(newsitems) > STEAM_NEWS_COUNT:
        raise SteamNewsResponseInvalidError
    candidates: list[SteamNewsCandidate] = []
    mismatched_item_count = 0
    truncated_excerpt_count = 0
    for ordinal, item in enumerate(newsitems, start=1):
        if type(item) is not dict or "appid" not in item:
            raise SteamNewsResponseInvalidError
        item_app_id = _strict_integer(item["appid"], minimum=1, maximum=UINT32_MAX)
        if item_app_id != app_id:
            mismatched_item_count += 1
            continue
        candidate, excerpt_was_truncated = _validate_news_item(
            item,
            app_id=app_id,
            ordinal=ordinal,
            fetched_at_utc=fetched_at_utc,
        )
        candidates.append(candidate)
        truncated_excerpt_count += int(excerpt_was_truncated)
    if newsitems and not candidates:
        raise SteamNewsResponseInvalidError
    gids = [candidate.news_gid for candidate in candidates]
    if len(set(gids)) != len(gids):
        raise SteamNewsResponseInvalidError
    return SteamNewsAppResult(
        app_id=app_id,
        candidates=tuple(candidates),
        mismatched_item_count=mismatched_item_count,
        truncated_excerpt_count=truncated_excerpt_count,
    )


def _error_for_app(
    category: SourceErrorCategory,
    *,
    app_id: int,
    index: int,
) -> SteamNewsIssue:
    messages = {
        "source_timeout": f"Steam News request for AppID {app_id} timed out.",
        "source_rate_limited": f"Steam News rate-limited AppID {app_id}.",
        "source_upstream": f"Steam News could not retrieve AppID {app_id}.",
        "source_response_invalid": (
            f"Steam News returned an invalid response for AppID {app_id}."
        ),
        "source_input": "The Steam News AppID request is invalid.",
    }
    return SteamNewsIssue(
        category=category,
        message=messages[category],
        field=f"app_ids[{index}]",
    )


def _partial_warning(
    *,
    app_id: int,
    mismatched_item_count: int,
    truncated_excerpt_count: int,
) -> SteamNewsIssue:
    clauses: list[str] = []
    if mismatched_item_count:
        item = "item" if mismatched_item_count == 1 else "items"
        verb = "was" if mismatched_item_count == 1 else "were"
        pronoun = "it" if mismatched_item_count == 1 else "they"
        clauses.append(
            f"{mismatched_item_count} {item} {verb} excluded because "
            f"{pronoun} belonged to another AppID"
        )
    if truncated_excerpt_count:
        excerpt = "excerpt" if truncated_excerpt_count == 1 else "excerpts"
        verb = "was" if truncated_excerpt_count == 1 else "were"
        clauses.append(
            f"{truncated_excerpt_count} {excerpt} {verb} shortened to the "
            "display-safe limit"
        )
    return SteamNewsIssue(
        category="source_partial",
        message=(
            f"Steam News returned a partial validated result for AppID {app_id}: "
            + "; ".join(clauses)
            + "."
        ),
    )


async def _fetch_one(
    client: SteamNewsClient,
    semaphore: asyncio.Semaphore,
    *,
    app_id: int,
    index: int,
    fetched_at_utc: str,
) -> _IndexedResult:
    try:
        async with semaphore:
            response = await asyncio.wait_for(
                client.fetch_news(app_id),
                timeout=PER_APP_TIMEOUT_SECONDS,
            )
        if response.status_code == 429:
            return _IndexedResult(
                index=index,
                error=_error_for_app("source_rate_limited", app_id=app_id, index=index),
            )
        if response.status_code != 200:
            return _IndexedResult(
                index=index,
                error=_error_for_app("source_upstream", app_id=app_id, index=index),
            )
        app_result = validate_steam_news_response(
            response,
            app_id=app_id,
            fetched_at_utc=fetched_at_utc,
        )
        warning = None
        if not app_result.candidates:
            warning = SteamNewsIssue(
                category="source_empty",
                message=f"Steam News returned no items for AppID {app_id}.",
            )
        elif app_result.mismatched_item_count or app_result.truncated_excerpt_count:
            warning = _partial_warning(
                app_id=app_id,
                mismatched_item_count=app_result.mismatched_item_count,
                truncated_excerpt_count=app_result.truncated_excerpt_count,
            )
        return _IndexedResult(index=index, app_result=app_result, warning=warning)
    except asyncio.CancelledError:
        raise
    except (TimeoutError, SteamNewsTimeoutError):
        return _IndexedResult(
            index=index,
            error=_error_for_app("source_timeout", app_id=app_id, index=index),
        )
    except SteamNewsResponseInvalidError:
        return _IndexedResult(
            index=index,
            error=_error_for_app("source_response_invalid", app_id=app_id, index=index),
        )
    except SteamNewsUpstreamError:
        return _IndexedResult(
            index=index,
            error=_error_for_app("source_upstream", app_id=app_id, index=index),
        )


def _all_failed_status(errors: Sequence[SteamNewsIssue]) -> int:
    categories = {error.category for error in errors}
    if categories == {"source_rate_limited"}:
        return 429
    if categories == {"source_timeout"}:
        return 504
    return 502


async def fetch_steam_news_candidates(
    client: SteamNewsClient,
    app_ids: Sequence[int],
    *,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> SteamNewsOperationResult:
    """Fetch up to five AppIDs with fixed concurrency and an overall budget."""

    fetched_at_utc = _operation_timestamp(clock)
    semaphore = asyncio.Semaphore(MAX_CONCURRENCY)
    indexed_results: list[_IndexedResult | None] = [None] * len(app_ids)

    async def run_one(index: int, app_id: int) -> None:
        indexed_results[index] = await _fetch_one(
            client,
            semaphore,
            app_id=app_id,
            index=index,
            fetched_at_utc=fetched_at_utc,
        )

    tasks = [
        asyncio.create_task(run_one(index, app_id))
        for index, app_id in enumerate(app_ids)
    ]
    try:
        await asyncio.wait_for(
            asyncio.gather(*tasks),
            timeout=OVERALL_TIMEOUT_SECONDS,
        )
    except TimeoutError:
        for task in tasks:
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        for index, result in enumerate(indexed_results):
            if result is None:
                indexed_results[index] = _IndexedResult(
                    index=index,
                    error=_error_for_app(
                        "source_timeout", app_id=app_ids[index], index=index
                    ),
                )
    except asyncio.CancelledError:
        for task in tasks:
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        raise

    results = [result for result in indexed_results if result is not None]
    results.sort(key=lambda result: result.index)
    app_results = [result.app_result for result in results if result.app_result]
    warnings = tuple(result.warning for result in results if result.warning)
    errors = tuple(result.error for result in results if result.error)
    if not app_results:
        return SteamNewsOperationResult(
            data=None,
            warnings=warnings,
            errors=errors,
            status_code=_all_failed_status(errors),
        )
    groups = [result.to_data() for result in app_results]
    total = sum(group["candidate_count"] for group in groups)
    if total > MAX_CANDIDATES or not math.isfinite(float(total)):
        raise RuntimeError("Steam News operation exceeded its candidate cap.")
    return SteamNewsOperationResult(
        data={
            "operation": "steam_news_candidate_fetch",
            "source_contract": STEAM_NEWS_CONTRACT,
            "requested_app_ids": list(app_ids),
            "fetched_at_utc": fetched_at_utc,
            "app_results": groups,
            "total_candidate_count": total,
        },
        warnings=warnings,
        errors=errors,
        status_code=200,
    )
