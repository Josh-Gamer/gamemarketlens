"""Bounded Steam News projection for C; no transport or evidence promotion.

The retired source-candidate API stays retired. Callers must separately bind
current identity, collection rights, accounting and permitted evidence uses.
"""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime, timedelta
from typing import Literal, Self

from pydantic import Field, field_validator, model_validator

from game_market_intel.public_links import public_link
from game_market_intel.research_reports.joint_contract import utc
from game_market_intel.research_reports.strategy_contract import Hash, Key
from game_market_intel.sources.itad_prices import bounded_json
from game_market_intel.sources.itad_projection import Closed

NEWS_BYTES = 262_144
NEWS_ITEMS = 20
NEWS_RECEIVED_CHARACTERS = 2048
NEWS_EXCERPT_CHARACTERS = 1200


class SteamNewsInvalid(ValueError):
    def __init__(self) -> None:
        super().__init__("Invalid bounded Steam News response.")


class SteamNewsRequest(Closed):
    version: Literal["steam-news-request-v1"] = "steam-news-request-v1"
    subject_id: Key
    steam_app_id: int = Field(gt=0, le=4_294_967_295)
    window_start: datetime
    window_end: datetime
    count: int = Field(default=5, ge=1, le=NEWS_ITEMS)
    _utc = field_validator("window_start", "window_end")(utc)

    @model_validator(mode="after")
    def bounded_window(self) -> Self:
        if (
            not timedelta(0)
            < self.window_end - self.window_start
            <= timedelta(days=365)
        ):
            raise ValueError("News requires a positive bounded publication window.")
        return self


class SteamNewsItem(Closed):
    ordinal: int = Field(ge=0, lt=NEWS_ITEMS)
    gid: str = Field(pattern=r"^[0-9]{1,20}$")
    title: str = Field(min_length=1, max_length=500)
    url: str = Field(min_length=1, max_length=2000)
    author: str = Field(max_length=300)
    feed_name: str = Field(min_length=1, max_length=160)
    feed_label: str = Field(min_length=1, max_length=300)
    reported_url_kind: Literal["internal", "external"]
    # Preserve the provider flag, not proof of hosting or publisher authorship.
    publisher_verified: Literal[False] = False
    published_at: datetime
    excerpt: str = Field(min_length=1, max_length=NEWS_EXCERPT_CHARACTERS)
    excerpt_sha256: Hash
    received_content_sha256: Hash
    received_characters: int = Field(gt=0, le=NEWS_RECEIVED_CHARACTERS)
    locally_truncated: bool
    reading_extent: Literal["api_excerpt"] = "api_excerpt"
    _utc = field_validator("published_at")(utc)

    @field_validator("url")
    @classmethod
    def source_link(cls, value: str) -> str:
        public_link(value.replace(" ", "%20"))
        return value

    @property
    def reading_url(self) -> str:
        # Retain the exact provider URL in the saved item; only its clickable
        # presentation percent-encodes spaces. No destination is followed.
        return public_link(self.url.replace(" ", "%20"))

    @model_validator(mode="after")
    def exact_excerpt(self) -> Self:
        if (
            self.excerpt_sha256 != hashlib.sha256(self.excerpt.encode()).hexdigest()
            or len(self.excerpt)
            != min(self.received_characters, NEWS_EXCERPT_CHARACTERS)
            or self.locally_truncated != (self.received_characters > len(self.excerpt))
            or (
                not self.locally_truncated
                and self.received_content_sha256 != self.excerpt_sha256
            )
        ):
            raise ValueError("News excerpt fingerprint or extent mismatch.")
        return self

    @property
    def locator(self) -> str:
        return f"/appnews/newsitems/{self.ordinal}/contents"


class SteamNewsOmission(Closed):
    ordinal: int = Field(ge=0, lt=NEWS_ITEMS)
    reason: Literal["foreign_app", "outside_publication_window", "empty_content"]


class SteamNewsSnapshot(Closed):
    version: Literal["steam-news-snapshot-v1"] = "steam-news-snapshot-v1"
    request: SteamNewsRequest
    retrieved_at: datetime
    response_sha256: Hash
    response_bytes: int = Field(gt=0, le=NEWS_BYTES)
    returned_items: int = Field(ge=0, le=NEWS_ITEMS)
    items: tuple[SteamNewsItem, ...]
    omissions: tuple[SteamNewsOmission, ...]
    coverage: Literal["bounded_publication_candidates"] = (
        "bounded_publication_candidates"
    )
    _utc = field_validator("retrieved_at")(utc)

    @model_validator(mode="after")
    def exact_scope(self) -> Self:
        ordinals = [row.ordinal for row in self.items] + [
            row.ordinal for row in self.omissions
        ]
        if (
            self.request.window_end > self.retrieved_at
            or self.returned_items > self.request.count
            or sorted(ordinals) != list(range(self.returned_items))
            or len({item.gid for item in self.items}) != len(self.items)
            or any(
                not self.request.window_start
                <= item.published_at
                <= self.request.window_end
                for item in self.items
            )
        ):
            raise ValueError("News snapshot scope or provenance mismatch.")
        return self


def _object(value: object) -> dict[str, object]:
    if type(value) is not dict:
        raise SteamNewsInvalid()
    return value


def _integer(value: object) -> int:
    if type(value) is not int:
        raise SteamNewsInvalid()
    return value


def _text(value: object, maximum: int, *, empty: bool = False) -> str:
    if (
        type(value) is not str
        or len(value) > maximum
        or (not empty and not value.strip())
    ):
        raise SteamNewsInvalid()
    if len(value.encode("utf-8")) > maximum * 4 or any(
        ord(char) < 32 and char not in "\n\r\t" for char in value
    ):
        raise SteamNewsInvalid()
    return value


def project_steam_news(
    body: bytes, request: SteamNewsRequest, retrieved_at: datetime
) -> SteamNewsSnapshot:
    """Project one response; do not follow URLs or treat excerpts as full articles."""
    try:
        if type(body) is not bytes or not 0 < len(body) <= NEWS_BYTES:
            raise SteamNewsInvalid()
        envelope = _object(bounded_json(body, maximum_items=NEWS_ITEMS))
        payload = _object(envelope["appnews"])
        if _integer(payload["appid"]) != request.steam_app_id:
            raise SteamNewsInvalid()
        rows = payload["newsitems"]
        if type(rows) is not list or len(rows) > request.count:
            raise SteamNewsInvalid()
        items, omissions, seen = [], [], set()
        for ordinal, value in enumerate(rows):
            row = _object(value)
            if _integer(row["appid"]) != request.steam_app_id:
                omissions.append(
                    SteamNewsOmission(ordinal=ordinal, reason="foreign_app")
                )
                continue
            gid = _text(row["gid"], 20)
            if gid in seen:
                raise SteamNewsInvalid()
            seen.add(gid)
            published = datetime.fromtimestamp(_integer(row["date"]), UTC)
            if published > retrieved_at:
                raise SteamNewsInvalid()
            if not request.window_start <= published <= request.window_end:
                omissions.append(
                    SteamNewsOmission(
                        ordinal=ordinal, reason="outside_publication_window"
                    )
                )
                continue
            content = _text(row["contents"], NEWS_RECEIVED_CHARACTERS, empty=True)
            if not content.strip():
                omissions.append(
                    SteamNewsOmission(ordinal=ordinal, reason="empty_content")
                )
                continue
            if type(row["is_external_url"]) is not bool:
                raise SteamNewsInvalid()
            excerpt = content[:NEWS_EXCERPT_CHARACTERS]
            items.append(
                SteamNewsItem(
                    ordinal=ordinal,
                    gid=gid,
                    title=_text(row["title"], 500),
                    url=_text(row["url"], 2000),
                    author=_text(row.get("author", ""), 300, empty=True),
                    feed_name=_text(row["feedname"], 160),
                    feed_label=_text(row["feedlabel"], 300),
                    reported_url_kind="external"
                    if row["is_external_url"]
                    else "internal",
                    published_at=published,
                    excerpt=excerpt,
                    excerpt_sha256=hashlib.sha256(excerpt.encode()).hexdigest(),
                    received_content_sha256=hashlib.sha256(
                        content.encode()
                    ).hexdigest(),
                    received_characters=len(content),
                    locally_truncated=len(content) > len(excerpt),
                )
            )
        return SteamNewsSnapshot(
            request=request,
            retrieved_at=retrieved_at,
            response_sha256=hashlib.sha256(body).hexdigest(),
            response_bytes=len(body),
            returned_items=len(rows),
            items=tuple(items),
            omissions=tuple(omissions),
        )
    except (ValueError, TypeError, KeyError, OverflowError, OSError):
        raise SteamNewsInvalid() from None
