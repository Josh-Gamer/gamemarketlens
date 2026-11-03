"""Bounded OpenCritic RapidAPI read and deterministic critic projection.

Only the published OpenCritic SwaggerHub 1.0.0 search/detail/review methods are
used. Provider responses are discarded after a strict whitelist projection.
"""

from __future__ import annotations

import asyncio
import json
import re
import time
import unicodedata
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any, Final, Literal, Self
from urllib.parse import urlsplit

import httpx
from pydantic import Field, SecretStr, model_validator

from game_market_intel.sources import itad_prices
from game_market_intel.sources.itad_projection import Closed, safe_url
from game_market_intel.sources.joint_native_bindings import NativeCriticBinding
from game_market_intel.sources.native_game_record import NativeGameRecord

HOST = "opencritic-api.p.rapidapi.com"
BASE_URL = f"https://{HOST}"
CONTRACT: Final = "opencritic_rapidapi_swaggerhub_1_0_0"
MAX_SEARCH_BYTES = 65_536
MAX_DETAIL_BYTES = 262_144
MAX_REVIEWS_BYTES = 262_144
MAX_RETAINED_REVIEWS = 10


type OpenCriticErrorCategory = Literal[
    "opencritic_identity_mismatch",
    "opencritic_unavailable",
    "opencritic_permission",
    "opencritic_rate_limited",
    "opencritic_timeout",
    "opencritic_upstream",
    "opencritic_response_invalid",
]


type OpenCriticDiagnostic = Literal[
    "projection",
    "http_status",
    "response_bytes",
    "json",
    "json_encoding",
    "json_syntax",
    "json_number",
    "json_duplicate",
    "json_constant",
    "json_bounds",
    "transport",
    "detail_shape",
    "type",
    "selection_method",
    "review_game_id",
    "steamId",
    "id",
    "name",
    "url",
    "Platforms",
    "updatedAt",
    "topCriticScore",
    "averageScore",
    "percentRecommended",
    "numReviews",
    "numTopCriticReviews",
    "review_page_shape",
    "review_page_size",
    "review_row",
    "review_game",
    "review_outlet",
    "review_outlet_id",
    "review_outlet_name",
    "review_external_url",
    "review_score",
    "review_score_format",
    "review_format_name",
    "review_format_short_name",
    "review_format_numeric",
    "review_format_base",
    "review_format_decimals",
    "review_recommendation",
    "review_published_date",
    "review_platforms",
    "review_snippet",
    "review_language",
    "review_record",
    "review_duplicate",
]
type OpenCriticReadStage = Literal["search", "detail", "reviews", "projection"]
type OpenCriticValueKind = Literal[
    "unknown",
    "null",
    "boolean",
    "integer",
    "number",
    "string",
    "array",
    "object",
]


@dataclass(repr=False)
class OpenCriticSourceError(Exception):
    category: OpenCriticErrorCategory
    diagnostic: OpenCriticDiagnostic = "projection"
    value_kind: OpenCriticValueKind = "unknown"

    def __str__(self) -> str:
        return self.category

    def __repr__(self) -> str:
        return "OpenCriticSourceError()"


def _invalid(
    diagnostic: OpenCriticDiagnostic = "projection",
    value_kind: OpenCriticValueKind = "unknown",
) -> OpenCriticSourceError:
    return OpenCriticSourceError("opencritic_response_invalid", diagnostic, value_kind)


def _kind(value: Any) -> OpenCriticValueKind:
    if value is None:
        return "null"
    if type(value) is bool:
        return "boolean"
    if type(value) is int:
        return "integer"
    if type(value) in (float, Decimal):
        return "number"
    if type(value) is str:
        return "string"
    if type(value) is list:
        return "array"
    if type(value) is dict:
        return "object"
    return "unknown"


def _field[T](name: OpenCriticDiagnostic, value: Any, read: Callable[[Any], T]) -> T:
    # Only a fixed field label and a finite type escape; never the field value.
    try:
        return read(value)
    except OpenCriticSourceError as error:
        raise OpenCriticSourceError(error.category, name, _kind(value)) from None
    except (ValueError, KeyError, TypeError):
        raise _invalid(name, _kind(value)) from None


def _critic_number(value: str) -> Decimal:
    # The supplier publishes averageScore=78.07692307692308. The ITAD
    # money decoder has a different precision contract; do not round this score.
    if len(value) > 32:
        raise _invalid("json_number")
    result = Decimal(value)
    if (
        not result.is_finite()
        or abs(result) > Decimal("1e20")
        or not -32 <= int(result.as_tuple().exponent) <= 20
    ):
        raise _invalid("json_number")
    return result


def _read_json(body: bytes) -> Any:
    try:
        return itad_prices.bounded_json(body, decimal_parser=_critic_number)
    except ValueError as error:
        code: OpenCriticDiagnostic = "json_bounds"
        if isinstance(error, UnicodeError):
            code = "json_encoding"
        elif isinstance(error, json.JSONDecodeError):
            code = "json_syntax"
        else:
            # Inspect only our fixed parser function identities, never frame locals,
            # paths, source text, exception text or any provider value.
            trace = error.__traceback__
            for _ in range(8):
                if trace is None:
                    break
                frame_code = trace.tb_frame.f_code
                if frame_code in (
                    itad_prices._number.__code__,
                    itad_prices._integer.__code__,
                ):
                    code = "json_number"
                    break
                if frame_code is itad_prices._unique.__code__:
                    code = "json_duplicate"
                    break
                if frame_code is itad_prices._constant.__code__:
                    code = "json_constant"
                    break
                trace = trace.tb_next
        raise _invalid(code) from None


def _identity(
    diagnostic: OpenCriticDiagnostic = "projection",
    value_kind: OpenCriticValueKind = "unknown",
) -> OpenCriticSourceError:
    return OpenCriticSourceError(
        category="opencritic_identity_mismatch",
        diagnostic=diagnostic,
        value_kind=value_kind,
    )


def _object(value: Any) -> dict[str, Any]:
    if type(value) is not dict:
        raise _invalid()
    return value


def _int(value: Any, *, positive: bool = False) -> int:
    if type(value) is not int or not (0 < value if positive else 0 <= value):
        raise _invalid()
    if value > 2_147_483_647:
        raise _invalid()
    return value


def _name(value: Any, maximum: int = 180) -> str:
    if type(value) is not str or not 1 <= len(value) <= maximum:
        raise _invalid()
    result = unicodedata.normalize("NFC", value)
    if (
        result != result.strip()
        or any(ord(char) < 32 or 127 <= ord(char) <= 159 for char in result)
        or any(char in result for char in "<>")
        or result.lstrip().startswith(("=", "+", "-", "@"))
    ):
        raise _invalid()
    return result


def _metric(value: Any, *, insufficient: bool = False) -> Decimal | None:
    if value is None:
        return None
    if type(value) not in (int, float, Decimal):
        raise _invalid()
    number = Decimal(str(value))
    if insufficient and number == -1:
        return None
    if not number.is_finite() or not 0 <= number <= 100:
        raise _invalid()
    return number


def _timestamp(value: Any) -> date | datetime | None:
    if value is None:
        return None
    if type(value) is not str or not 10 <= len(value) <= 40:
        raise _invalid()
    try:
        if len(value) == 10:
            return date.fromisoformat(value)
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise _invalid() from None
    if result.tzinfo is None:
        raise _invalid()
    return result


def _published_date(value: Any) -> date | None:
    if value is None:
        return None
    stamp = _timestamp(value)
    return stamp.date() if isinstance(stamp, datetime) else stamp


def _canonical_url(value: Any, game_id: int) -> str:
    if value is None:
        return f"https://opencritic.com/game/{game_id}"
    if type(value) is not str:
        raise _invalid()
    url = safe_url(value)
    split = urlsplit(url)
    parts = split.path.removesuffix("/").split("/")
    if (
        split.hostname not in {"opencritic.com", "www.opencritic.com"}
        or split.query
        or split.fragment
        or parts[:3] != ["", "game", str(game_id)]
        or len(parts) not in {3, 4}
        or (
            len(parts) == 4
            and (not parts[3] or parts[3] in {".", ".."} or "%" in parts[3])
        )
    ):
        raise _identity()
    return url


def _platforms(value: Any) -> tuple[str, ...] | None:
    if value is None:
        return None
    if type(value) is not list or len(value) > 64:
        raise _invalid()
    result: list[str] = []
    for item in value:
        name = _name(_object(item).get("name"), 100)
        if name not in result:
            result.append(name)
    return tuple(result)


type OpenCriticSelectionMethod = Literal[
    "official_steam_cross_id", "author_confirmed_candidate", "wikidata_cross_id"
]


class OpenCriticBinding(Closed):
    igdb_id: int = Field(gt=0)
    steam_app_id: int | None = Field(gt=0, le=2_147_483_647)
    opencritic_game_id: int = Field(gt=0)
    selection_revision: int = Field(gt=0)
    contract: Literal["opencritic_rapidapi_swaggerhub_1_0_0"] = CONTRACT
    selection_method: OpenCriticSelectionMethod = "official_steam_cross_id"

    @model_validator(mode="after")
    def binding_method(self) -> Self:
        if (
            self.selection_method == "official_steam_cross_id"
            and self.steam_app_id is None
        ):
            raise ValueError("Official cross-ID binding requires the IGDB Steam ID.")
        return self


class OpenCriticInitialScope(Closed):
    """Author-confirmed game scope, before a root has an observed binding.

    steam_app_id is an optional expected reference, not an observed cross-ID.
    This configuration-only type is never accepted as stored report provenance.
    """

    igdb_id: int = Field(gt=0)
    steam_app_id: int | None = Field(gt=0, le=2_147_483_647)
    opencritic_game_id: int = Field(gt=0)
    contract: Literal["opencritic_rapidapi_swaggerhub_1_0_0"] = CONTRACT
    selection_method: Literal["resolve_from_detail"]
    allow_missing_game_type: bool = False

    @model_validator(mode="after")
    def confirmed_missing_type_scope(self) -> Self:
        if self.allow_missing_game_type and (
            self.igdb_id != 14593
            or self.opencritic_game_id != 4002
            or self.steam_app_id != 367520
        ):
            raise ValueError(
                "Missing game type requires the confirmed Hollow Knight scope."
            )
        return self


type OpenCriticRequestedMethod = (
    OpenCriticSelectionMethod | Literal["resolve_from_detail"]
)


class OpenCriticReview(Closed):
    outlet_id: int = Field(gt=0)
    outlet_name: str = Field(min_length=1, max_length=180)
    external_url: str = Field(min_length=1, max_length=2048)
    published_date: date | None
    platforms: tuple[str, ...] | None
    normalized_score: Decimal | None = Field(ge=0, le=100)
    score_format_name: str | None
    score_format_short_name: str | None
    original_numeric_score: Decimal | None = Field(ge=0)
    score_base: Decimal | None = Field(default=None, gt=0, le=1000)
    score_decimals: int | None = Field(default=None, ge=0, le=6)
    recommendation_signal: Decimal | None
    snippet: str | None = Field(default=None, max_length=800, repr=False)
    language: str | None = Field(default=None, max_length=50)
    numeric: bool | None = None
    band: Literal["high", "low"] = "high"

    @model_validator(mode="after")
    def safe_projection(self) -> Self:
        if (
            self.external_url != safe_url(self.external_url)
            or self.outlet_name != _name(self.outlet_name)
            or self.snippet != _snippet(self.snippet)
        ):
            raise ValueError("Invalid retained critic text or link.")
        for value, maximum in (
            (self.score_format_name, 120),
            (self.score_format_short_name, 80),
            (self.language, 50),
        ):
            if value is not None and value != _name(value, maximum):
                raise ValueError("Invalid critic metadata.")
        if self.platforms is not None:
            if len(self.platforms) > 64 or len(set(self.platforms)) != len(
                self.platforms
            ):
                raise ValueError("Invalid critic platform coverage.")
            for platform in self.platforms:
                if platform != _name(platform, 100):
                    raise ValueError("Invalid critic platform name.")
        expected = (
            self.normalized_score / self.score_base
            if self.numeric is True
            and self.normalized_score is not None
            and self.score_base is not None
            else None
        )
        if self.original_numeric_score != expected:
            raise ValueError("Critic score conversion changed.")
        if self.recommendation_signal is not None and (
            not self.recommendation_signal.is_finite()
            or abs(self.recommendation_signal) > 1_000_000
        ):
            raise ValueError("Invalid critic recommendation signal.")
        return self


class OpenCriticSnapshot(Closed):
    binding: OpenCriticBinding | NativeCriticBinding
    title: str = Field(min_length=1, max_length=180)
    canonical_url: str = Field(min_length=1, max_length=2048)
    retrieved_at: datetime
    provider_updated_at: date | datetime | None
    game_platforms: tuple[str, ...] | None
    top_critic_average: Decimal | None = Field(ge=0, le=100)
    all_numeric_review_average: Decimal | None = Field(ge=0, le=100)
    critics_recommend_percent: Decimal | None = Field(ge=0, le=100)
    all_review_count: int | None = Field(ge=0)
    top_critic_review_count: int | None = Field(ge=0)
    reviews: tuple[OpenCriticReview, ...] = Field(max_length=10)
    returned_review_count: int = Field(ge=0, le=256)
    excluded_review_count: int = Field(ge=0, le=256)
    review_sort: Literal["score_desc_asc_first_pages"] = "score_desc_asc_first_pages"
    coverage: Literal["available", "partial"] = "available"
    limitation: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def safe_snapshot(self) -> Self:
        limitation = self.limitation
        if limitation == "opencritic_review_links_excluded":
            limitation = None
        elif limitation is not None:
            limitation = limitation.removeprefix("opencritic_review_links_excluded; ")
        if (
            self.title != _name(self.title)
            or self.canonical_url
            != _canonical_url(
                self.canonical_url,
                self.binding.opencritic_game_id,
            )
            or self.retrieved_at.tzinfo is None
            or self.retrieved_at.utcoffset() != UTC.utcoffset(self.retrieved_at)
            or self.returned_review_count - len(self.reviews)
            != self.excluded_review_count
            or len({row.external_url for row in self.reviews}) != len(self.reviews)
            or len({row.outlet_id for row in self.reviews}) != len(self.reviews)
            or limitation
            not in {
                None,
                "opencritic_timeout",
                "opencritic_rate_limited",
                "opencritic_upstream",
                "opencritic_unavailable",
                "opencritic_game_type_not_supplied",
                "opencritic_game_type_not_supplied; opencritic_timeout",
                "opencritic_game_type_not_supplied; opencritic_rate_limited",
                "opencritic_game_type_not_supplied; opencritic_upstream",
                "opencritic_game_type_not_supplied; opencritic_unavailable",
            }
            or (self.limitation != limitation and self.excluded_review_count == 0)
            or (
                limitation is not None
                and limitation.startswith("opencritic_game_type_not_supplied")
                and self.binding.selection_method != "wikidata_cross_id"
                and not (
                    isinstance(self.binding, OpenCriticBinding)
                    and self.binding.selection_method == "official_steam_cross_id"
                    and self.binding.steam_app_id is not None
                )
                and (
                    self.binding.igdb_id != 14593
                    or self.binding.opencritic_game_id != 4002
                    or self.title.casefold() != "hollow knight"
                    or self.binding.steam_app_id not in (None, 367520)
                )
            )
        ):
            raise ValueError("Invalid critic snapshot provenance.")
        if self.binding.igdb_id is not None:
            _int(self.binding.igdb_id, positive=True)
        for identifier in (
            self.binding.opencritic_game_id,
            self.binding.selection_revision,
        ):
            _int(identifier, positive=True)
        if self.provider_updated_at is not None:
            _timestamp(self.provider_updated_at.isoformat())
        if self.game_platforms is not None:
            if len(self.game_platforms) > 64:
                raise ValueError("Invalid critic game platforms.")
            if len(set(self.game_platforms)) != len(self.game_platforms):
                raise ValueError("Duplicate critic game platforms.")
            for platform in self.game_platforms:
                if platform != _name(platform, 100):
                    raise ValueError("Invalid critic platform.")
        for band in ("high", "low"):
            if sum(row.band == band for row in self.reviews) > 5:
                raise ValueError("Critic page retention exceeded.")
        expected = (
            "partial" if self.limitation or len(self.reviews) < 2 else "available"
        )
        if self.coverage != expected:
            raise ValueError("Critic coverage does not match its acquisition.")
        return self


def _snippet(value: Any) -> str | None:
    # Preserve accepted quotes verbatim. Reject, never sanitize into a new quote.
    if value is None or value == "":
        return None
    if type(value) is not str:
        raise _invalid()
    if (
        len(value) > 800
        or not value.strip()
        or any(ord(c) < 32 or 127 <= ord(c) <= 159 for c in value)
        or any(c in value for c in "<>")
        or value != value.strip()
        or value.startswith(("=", "+", "-", "@"))
        or any(
            token in value.casefold()
            for token in (
                "ignore previous",
                "ignore all instructions",
                "system prompt",
                "api key",
                "reveal secrets",
                "reveal keys",
                "bearer ",
                "sk-proj-",
                "忽略之前",
                "忽略所有指令",
                "系统提示词",
                "泄露密钥",
            )
        )
    ):
        return None
    return value


def _review(value: Any, game_id: int) -> OpenCriticReview | None:
    row = _field("review_row", value, _object)
    game = row.get("game")
    if game is not None:
        game_obj = _field("review_game", game, _object)
        if game_obj.get("id") != game_id:
            raise _identity("review_game_id", _kind(game_obj.get("id")))
    outlet = row.get("Outlet")
    if outlet is None:
        return None
    outlet_obj = _field("review_outlet", outlet, _object)
    if "id" not in outlet_obj or "name" not in outlet_obj:
        return None
    raw_url = row.get("externalUrl")
    if type(raw_url) is not str:
        return None
    score = _field("review_score", row.get("score"), _metric)
    fmt_value = row.get("ScoreFormat")
    fmt = (
        _field("review_score_format", fmt_value, _object)
        if fmt_value is not None
        else None
    )
    fmt_name = fmt_short = None
    original: Decimal | None = None
    divisor: Decimal | None = None
    decimals: int | None = None
    numeric: bool | None = None
    if fmt is not None:
        fmt_name = (
            _field("review_format_name", fmt["name"], lambda value: _name(value, 120))
            if fmt.get("name") is not None
            else None
        )
        fmt_short = (
            _field(
                "review_format_short_name",
                fmt["shortName"],
                lambda value: _name(value, 80),
            )
            if fmt.get("shortName") is not None
            else None
        )
        numeric = fmt.get("isNumeric")
        if type(numeric) is not bool:
            raise _invalid("review_format_numeric", _kind(numeric))
        if numeric and fmt.get("base") is not None:
            base = fmt["base"]
            if type(base) not in (int, float, Decimal):
                raise _invalid("review_format_base", _kind(base))
            divisor = Decimal(str(base))
            if not divisor.is_finite() or not 0 < divisor <= 1000:
                raise _invalid("review_format_base", _kind(base))
            original = score / divisor if score is not None else None
        if fmt.get("numDecimals") is not None:
            decimals = _field("review_format_decimals", fmt["numDecimals"], _int)
            if decimals > 6:
                raise _invalid("review_format_decimals", _kind(fmt["numDecimals"]))
    signal = row.get("npScore")
    if signal is not None:
        if type(signal) not in (int, float, Decimal):
            raise _invalid("review_recommendation", _kind(signal))
        signal = Decimal(str(signal))
        if not signal.is_finite() or abs(signal) > 1_000_000:
            raise _invalid("review_recommendation", _kind(row.get("npScore")))
    try:
        return OpenCriticReview(
            outlet_id=_field(
                "review_outlet_id",
                outlet_obj["id"],
                lambda value: _int(value, positive=True),
            ),
            outlet_name=_field("review_outlet_name", outlet_obj["name"], _name),
            external_url=_field("review_external_url", raw_url, safe_url),
            published_date=_field(
                "review_published_date", row.get("publishedDate"), _published_date
            ),
            platforms=_field("review_platforms", row.get("Platforms"), _platforms),
            normalized_score=score,
            score_format_name=fmt_name,
            score_format_short_name=fmt_short,
            original_numeric_score=original,
            score_base=divisor,
            score_decimals=decimals,
            recommendation_signal=signal,
            numeric=numeric,
            snippet=_field("review_snippet", row.get("snippet"), _snippet),
            language=(
                _field(
                    "review_language", row["language"], lambda value: _name(value, 50)
                )
                if row.get("language")
                else None
            ),
        )
    except (ValueError, KeyError, TypeError):
        raise _invalid("review_record", "object") from None


def project_opencritic(
    detail: Any,
    reviews: Any,
    *,
    igdb_id: int | None,
    steam_app_id: int | None,
    title: str,
    revision: int,
    expected_id: int,
    retrieved_at: datetime,
    low_reviews: Any = None,
    limitation: str | None = None,
    selection_method: OpenCriticSelectionMethod = "official_steam_cross_id",
    allow_missing_game_type: bool = False,
    selected_game_type: str = "base_game",
    verified_steam_base: bool = False,
    native_wikidata_id: str | None = None,
    alternate_title: str | None = None,
) -> OpenCriticSnapshot:
    game = _field("detail_shape", detail, _object)
    supplier_steam = game.get("steamId")
    if supplier_steam is not None and (
        type(supplier_steam) is not str
        or not supplier_steam.isascii()
        or not supplier_steam.isdecimal()
        or not 1 <= len(supplier_steam) <= 10
        or supplier_steam.startswith("0")
    ):
        raise _invalid("steamId", _kind(supplier_steam))
    if (
        _field("id", game.get("id"), lambda value: _int(value, positive=True))
        != expected_id
    ):
        raise _identity("id", _kind(game.get("id")))
    missing_type_confirmed = (
        allow_missing_game_type
        and igdb_id == 14593
        and expected_id == 4002
        and steam_app_id in (None, 367520)
        and _name(title).casefold() == "hollow knight"
        and game.get("type") is None
    ) or (selection_method == "wikidata_cross_id" and game.get("type") is None)
    missing_type_confirmed = missing_type_confirmed or (
        verified_steam_base
        and igdb_id is not None
        and selected_game_type == "base_game"
        and selection_method == "official_steam_cross_id"
        and steam_app_id is not None
        and supplier_steam == str(steam_app_id)
        and game.get("type") is None
    )
    if (
        not _selected_type_matches(game.get("type"), selected_game_type)
        and not missing_type_confirmed
    ):
        raise _identity("type", _kind(game.get("type")))
    if missing_type_confirmed:
        limitation = "opencritic_game_type_not_supplied" + (
            f"; {limitation}" if limitation else ""
        )
    if (
        supplier_steam is not None
        and steam_app_id is not None
        and supplier_steam != str(steam_app_id)
    ) or (
        selection_method == "official_steam_cross_id"
        and (steam_app_id is None or supplier_steam != str(steam_app_id))
    ):
        raise _identity("steamId", _kind(supplier_steam))
    if (
        selection_method == "author_confirmed_candidate"
        and supplier_steam is not None
        and steam_app_id is not None
    ) or selection_method not in {
        "official_steam_cross_id",
        "author_confirmed_candidate",
        "wikidata_cross_id",
    }:
        raise _identity("selection_method", "string")
    titles = {_name(title).casefold()}
    if alternate_title is not None:
        if selection_method != "wikidata_cross_id":
            raise _identity("selection_method", "string")
        titles.add(_name(alternate_title).casefold())
    if _field("name", game.get("name"), _name).casefold() not in titles:
        raise _identity("name", _kind(game.get("name")))
    pages = (("high", reviews), ("low", low_reviews if low_reviews is not None else []))
    projected: list[OpenCriticReview] = []
    seen_urls: dict[str, OpenCriticReview] = {}
    seen_outlets: set[int] = set()
    returned = 0
    excluded_links = 0
    for band, page in pages:
        if type(page) is not list:
            raise _invalid("review_page_shape", _kind(page))
        if len(page) > 128:
            raise _invalid("review_page_size", "array")
        returned += len(page)
        accepted: list[OpenCriticReview] = []
        # The actual supplier page can exceed its documented ten rows. Retain
        # the original project inspection window and the existing JSON bound.
        for item in page[:10]:
            try:
                row = _review(item, expected_id)
            except OpenCriticSourceError as error:
                if (
                    error.category != "opencritic_response_invalid"
                    or error.diagnostic != "review_external_url"
                ):
                    raise
                # Keep the URL guard intact. An ineligible attribution link
                # excludes only its review; identity was checked first.
                excluded_links += 1
                continue
            if row is not None:
                previous = seen_urls.get(row.external_url)
                if previous is not None:
                    if previous != row:
                        raise _invalid("review_duplicate", "object")
                    continue
                seen_urls[row.external_url] = row
                accepted.append(row)
        # Numeric scores only determine the ordering; unscored is never zero.
        accepted.sort(
            key=lambda row: (
                row.normalized_score is None or row.numeric is not True,
                (-row.normalized_score if band == "high" else row.normalized_score)
                if row.normalized_score is not None
                else Decimal(0),
                -(row.published_date or date.min).toordinal(),
                row.outlet_id,
                row.external_url,
            )
        )
        retained = 0
        for row in accepted:
            if row.outlet_id in seen_outlets or retained >= 5:
                continue
            projected.append(row.model_copy(update={"band": band}))
            seen_outlets.add(row.outlet_id)
            retained += 1
    if excluded_links:
        limitation = "opencritic_review_links_excluded" + (
            f"; {limitation}" if limitation else ""
        )
    return OpenCriticSnapshot(
        binding=OpenCriticBinding(
            igdb_id=igdb_id,
            steam_app_id=steam_app_id,
            opencritic_game_id=expected_id,
            selection_revision=revision,
            selection_method=selection_method,
        )
        if igdb_id is not None
        else NativeCriticBinding.model_validate(
            {
                "native_identity": "wikidata"
                if selection_method == "wikidata_cross_id"
                else "provider"
                if selection_method == "author_confirmed_candidate"
                else "steam",
                "steam_app_id": steam_app_id,
                "wikidata_id": native_wikidata_id,
                "opencritic_game_id": expected_id,
                "selection_revision": revision,
                "selection_method": selection_method,
            }
        ),
        title=_name(game["name"]),
        canonical_url=_field(
            "url", game.get("url"), lambda value: _canonical_url(value, expected_id)
        ),
        retrieved_at=retrieved_at,
        provider_updated_at=_field("updatedAt", game.get("updatedAt"), _timestamp),
        game_platforms=_field("Platforms", game.get("Platforms"), _platforms),
        top_critic_average=_field(
            "topCriticScore",
            game.get("topCriticScore"),
            lambda value: _metric(value, insufficient=True),
        ),
        all_numeric_review_average=_field(
            "averageScore",
            game.get("averageScore"),
            lambda value: _metric(value, insufficient=True),
        ),
        critics_recommend_percent=_field(
            "percentRecommended",
            game.get("percentRecommended"),
            lambda value: _metric(value, insufficient=True),
        ),
        all_review_count=(
            _field("numReviews", game["numReviews"], _int)
            if game.get("numReviews") is not None
            else None
        ),
        top_critic_review_count=(
            _field("numTopCriticReviews", game["numTopCriticReviews"], _int)
            if game.get("numTopCriticReviews") is not None
            else None
        ),
        reviews=tuple(projected[:MAX_RETAINED_REVIEWS]),
        returned_review_count=returned,
        excluded_review_count=returned - len(projected),
        coverage="partial" if limitation or len(projected) < 2 else "available",
        limitation=limitation,
    )


def _selected_type_matches(value: Any, selected: str) -> bool:
    kinds = {
        "base_game": ("BASE",),
        "unknown": ("BASE",),
        "remake": ("BASE", "REMAKE"),
        "remaster": ("BASE", "REMASTER"),
        "port": ("BASE",),
        "expanded_game": ("BASE",),
        "version": ("BASE",),
        "single_game_bundle": ("BASE",),
        "dlc": ("DLC",),
        "expansion": ("EXPANSION", "DLC"),
        "standalone_expansion": ("BASE", "EXPANSION"),
        "episode": ("EPISODE", "DLC"),
    }
    return type(value) is str and value in kinds.get(selected, ())


def _require_discovery_identity(
    detail: Any,
    *,
    game_id: int,
    steam_app_id: int,
    title: str,
    selected_game_type: str = "base_game",
    verified_steam_base: bool = False,
) -> None:
    """No title-only binding; missing type needs an independent exact base chain."""
    game = _field("detail_shape", detail, _object)
    if (
        _field("id", game.get("id"), lambda value: _int(value, positive=True))
        != game_id
    ):
        raise _identity("id", _kind(game.get("id")))
    if _field("name", game.get("name"), _name).casefold() != title.casefold():
        raise _identity("name", _kind(game.get("name")))
    game_type = game.get("type")
    if game_type is not None and not _selected_type_matches(
        game_type, selected_game_type
    ):
        raise _identity("type", _kind(game_type))
    steam = game.get("steamId")
    if steam is not None:
        if (
            type(steam) is not str
            or not steam.isascii()
            or not steam.isdecimal()
            or not 1 <= len(steam) <= 10
            or steam.startswith("0")
        ):
            raise _invalid("steamId", _kind(steam))
        if steam != str(steam_app_id):
            raise _identity("steamId", "string")
    # Only after every supplied identity agrees may absence become no binding.
    for field in ("type", "steamId"):
        if game.get(field) is None and not (
            field == "type"
            and verified_steam_base
            and selected_game_type == "base_game"
            and steam == str(steam_app_id)
        ):
            raise OpenCriticSourceError("opencritic_unavailable", field, "null")


class OpenCriticCriticSource:
    """Bounded discovery and critic reads, without automatic retries."""

    def __init__(
        self,
        key: SecretStr,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        on_request: Callable[[httpx.Request], Awaitable[None]] | None = None,
        on_rejection: Callable[
            [OpenCriticReadStage, OpenCriticDiagnostic, OpenCriticValueKind], None
        ]
        | None = None,
        utc_clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if type(key) is not SecretStr or not key.get_secret_value().strip():
            raise _invalid()
        self._key = key
        self._transport = transport
        self._on_request = on_request
        self._on_rejection = on_rejection
        self._utc_clock = utc_clock
        self._clock = clock

    def __repr__(self) -> str:
        return "OpenCriticCriticSource()"

    def for_execution(
        self,
        authorize: Callable[[], Awaitable[None]],
    ) -> OpenCriticCriticSource:
        count = 0

        async def before_request(request: httpx.Request) -> None:
            nonlocal count
            await authorize()
            if count >= 3:
                raise OpenCriticSourceError("opencritic_unavailable")
            count += 1
            if self._on_request is not None:
                await self._on_request(request)

        return OpenCriticCriticSource(
            self._key,
            transport=self._transport,
            on_request=before_request,
            on_rejection=self._on_rejection,
            utc_clock=self._utc_clock,
            clock=self._clock,
        )

    async def inspect_record(self, identity: int) -> NativeGameRecord:
        """Read one native record; no search, reviews or cross-provider request."""
        _int(identity, positive=True)
        try:
            deadline = self._clock() + 6.0
            async with asyncio.timeout(6.0):
                async with httpx.AsyncClient(
                    transport=self._transport, trust_env=False, follow_redirects=False
                ) as client:
                    game = _object(
                        await self._get(
                            client,
                            f"/game/{identity}",
                            None,
                            MAX_DETAIL_BYTES,
                            6.0,
                            deadline,
                        )
                    )
            if game.get("id") != identity or not _selected_type_matches(
                game.get("type"), "base_game"
            ):
                raise _identity()
            supplier_steam = game.get("steamId")
            if supplier_steam is not None and (
                type(supplier_steam) is not str
                or re.fullmatch(r"[1-9][0-9]{0,9}", supplier_steam) is None
                or int(supplier_steam) > 4_294_967_295
            ):
                raise _invalid("steamId", _kind(supplier_steam))
            return NativeGameRecord(
                provider="opencritic",
                provider_id=str(identity),
                title=_name(game.get("name")),
                source_url=_canonical_url(game.get("url"), identity),
                steam_app_id=int(supplier_steam) if supplier_steam else None,
            )
        except OpenCriticSourceError:
            raise
        except (TimeoutError, httpx.TimeoutException):
            raise OpenCriticSourceError("opencritic_timeout") from None
        except httpx.HTTPError:
            raise OpenCriticSourceError("opencritic_upstream") from None
        except (UnicodeError, ValueError, KeyError, TypeError):
            raise _invalid() from None

    async def discover_binding(
        self,
        *,
        igdb_id: int | None,
        steam_app_id: int,
        title: str,
        revision: int,
        selected_game_type: str = "base_game",
        verified_steam_base: bool = False,
    ) -> OpenCriticBinding | NativeCriticBinding:
        """Resolve the official Steam cross-ID before report generation."""
        if igdb_id is not None:
            _int(igdb_id, positive=True)
        _int(steam_app_id, positive=True)
        _int(revision, positive=True)
        title = _name(title)
        deadline = self._clock() + 18.0
        stage: OpenCriticReadStage = "search"
        try:
            async with asyncio.timeout(18.0):
                async with httpx.AsyncClient(
                    transport=self._transport, trust_env=False, follow_redirects=False
                ) as client:
                    search = await self._get(
                        client,
                        "/game/search",
                        {"criteria": title},
                        MAX_SEARCH_BYTES,
                        4.0,
                        deadline,
                    )
                    if type(search) is not list or len(search) > 128:
                        raise _invalid()
                    exact = {
                        _int(_object(item).get("id"), positive=True)
                        for item in search
                        if type(item) is dict
                        and type(item.get("name")) is str
                        and _name(item["name"]).casefold() == title.casefold()
                    }
                    if not exact:
                        raise OpenCriticSourceError("opencritic_unavailable")
                    if len(exact) != 1:
                        raise _identity()
                    game_id = next(iter(exact))
                    stage = "detail"
                    detail = await self._get(
                        client,
                        f"/game/{game_id}",
                        None,
                        MAX_DETAIL_BYTES,
                        6.0,
                        deadline,
                    )
                    _require_discovery_identity(
                        detail,
                        game_id=game_id,
                        steam_app_id=steam_app_id,
                        title=title,
                        selected_game_type=selected_game_type,
                        verified_steam_base=verified_steam_base and igdb_id is not None,
                    )
                    return project_opencritic(
                        detail,
                        [],
                        igdb_id=igdb_id,
                        steam_app_id=steam_app_id,
                        title=title,
                        revision=revision,
                        expected_id=game_id,
                        retrieved_at=self._utc_clock(),
                        selected_game_type=selected_game_type,
                        verified_steam_base=verified_steam_base,
                    ).binding
        except OpenCriticSourceError as error:
            if self._on_rejection is not None:
                self._on_rejection(stage, error.diagnostic, error.value_kind)
            raise
        except (TimeoutError, httpx.TimeoutException):
            raise OpenCriticSourceError("opencritic_timeout") from None
        except httpx.HTTPError:
            raise OpenCriticSourceError("opencritic_upstream") from None
        except (UnicodeError, ValueError, KeyError, TypeError):
            raise _invalid() from None

    async def acquire(
        self,
        *,
        igdb_id: int | None,
        steam_app_id: int | None,
        title: str,
        revision: int,
        expected_id: int | None = None,
        selection_method: OpenCriticRequestedMethod = "official_steam_cross_id",
        allow_missing_game_type: bool = False,
        expected_selection_method: OpenCriticSelectionMethod | None = None,
        selected_game_type: str = "base_game",
        verified_steam_base: bool = False,
        native_wikidata_id: str | None = None,
        alternate_title: str | None = None,
    ) -> OpenCriticSnapshot:
        if expected_selection_method is not None and (
            selection_method != "resolve_from_detail"
            or expected_selection_method
            not in {"official_steam_cross_id", "author_confirmed_candidate"}
        ):
            raise _identity("selection_method", "string")
        if igdb_id is not None:
            _int(igdb_id, positive=True)
        elif selection_method not in {
            "official_steam_cross_id",
            "wikidata_cross_id",
            "author_confirmed_candidate",
        }:
            raise _identity("selection_method", "string")
        elif selection_method == "wikidata_cross_id" and (
            native_wikidata_id is None
            or re.fullmatch(r"Q[1-9][0-9]{0,19}", native_wikidata_id) is None
        ):
            raise _identity("selection_method", "string")
        if steam_app_id is not None:
            _int(steam_app_id, positive=True)
        if (
            selection_method
            not in {
                "official_steam_cross_id",
                "author_confirmed_candidate",
                "resolve_from_detail",
                "wikidata_cross_id",
            }
            or (
                allow_missing_game_type
                and (
                    selection_method != "resolve_from_detail"
                    or igdb_id != 14593
                    or expected_id != 4002
                    or steam_app_id not in (None, 367520)
                    or _name(title).casefold() != "hollow knight"
                )
            )
            or (
                verified_steam_base
                and (
                    selection_method != "official_steam_cross_id"
                    or igdb_id is None
                    or steam_app_id is None
                    or selected_game_type != "base_game"
                )
            )
            or (selection_method == "official_steam_cross_id" and steam_app_id is None)
            or (
                selection_method
                in {
                    "author_confirmed_candidate",
                    "resolve_from_detail",
                    "wikidata_cross_id",
                }
                and expected_id is None
            )
        ):
            raise _identity()
        _int(revision, positive=True)
        title = _name(title)
        if alternate_title is not None and (
            selection_method != "wikidata_cross_id" or expected_id is None
        ):
            raise _identity("selection_method", "string")
        if expected_id is not None:
            _int(expected_id, positive=True)
        deadline = self._clock() + 18.0
        stage: OpenCriticReadStage = "search" if expected_id is None else "detail"
        try:
            async with asyncio.timeout(18.0):
                async with httpx.AsyncClient(
                    transport=self._transport,
                    trust_env=False,
                    follow_redirects=False,
                    event_hooks={"request": [self._on_request]}
                    if self._on_request
                    else None,
                ) as client:
                    game_id = expected_id
                    if game_id is None:
                        search = await self._get(
                            client,
                            "/game/search",
                            {"criteria": title},
                            MAX_SEARCH_BYTES,
                            4.0,
                            deadline,
                        )
                        if type(search) is not list or len(search) > 128:
                            raise _invalid()
                        exact = {
                            _int(_object(item).get("id"), positive=True)
                            for item in search
                            if type(item) is dict
                            and type(item.get("name")) is str
                            and _name(item["name"]).casefold() == title.casefold()
                        }
                        if len(exact) != 1:
                            raise _identity()
                        game_id = next(iter(exact))
                    stage = "detail"
                    detail = await self._get(
                        client,
                        f"/game/{game_id}",
                        None,
                        MAX_DETAIL_BYTES,
                        6.0,
                        deadline,
                    )
                    # Resolve only the already authorized initial game scope,
                    # using this one detail. The strict projector still rejects
                    # malformed or conflicting IDs, titles and game types.
                    resolved_method: OpenCriticSelectionMethod
                    if selection_method == "resolve_from_detail":
                        resolved_method = (
                            "official_steam_cross_id"
                            if steam_app_id is not None
                            and _field("detail_shape", detail, _object).get("steamId")
                            is not None
                            else "author_confirmed_candidate"
                        )
                    else:
                        resolved_method = selection_method
                    if (
                        expected_selection_method is not None
                        and resolved_method != expected_selection_method
                    ):
                        raise _identity("selection_method", "string")
                    # Revalidate the fixed binding before reviews or partial output.
                    project_opencritic(
                        detail,
                        [],
                        igdb_id=igdb_id,
                        steam_app_id=steam_app_id,
                        title=title,
                        revision=revision,
                        expected_id=game_id,
                        selection_method=resolved_method,
                        allow_missing_game_type=allow_missing_game_type,
                        selected_game_type=selected_game_type,
                        verified_steam_base=verified_steam_base,
                        native_wikidata_id=native_wikidata_id,
                        alternate_title=alternate_title,
                        retrieved_at=self._utc_clock(),
                    )
                    pages: list[Any] = [[], []]
                    limitation = None
                    for ordinal, order in enumerate(("desc", "asc")):
                        stage = "reviews"
                        try:
                            pages[ordinal] = await self._get(
                                client,
                                f"/review/game/{game_id}",
                                {"sort": "score", "order": order, "skip": "0"},
                                MAX_REVIEWS_BYTES,
                                4.0,
                                deadline,
                            )
                        except OpenCriticSourceError as error:
                            if error.category not in {
                                "opencritic_timeout",
                                "opencritic_rate_limited",
                                "opencritic_upstream",
                                "opencritic_unavailable",
                            }:
                                raise
                            limitation = error.category
                            break
                    stage = "projection"
                    return project_opencritic(
                        detail,
                        pages[0],
                        low_reviews=pages[1],
                        limitation=limitation,
                        igdb_id=igdb_id,
                        steam_app_id=steam_app_id,
                        title=title,
                        revision=revision,
                        expected_id=game_id,
                        selection_method=resolved_method,
                        allow_missing_game_type=allow_missing_game_type,
                        selected_game_type=selected_game_type,
                        verified_steam_base=verified_steam_base,
                        native_wikidata_id=native_wikidata_id,
                        alternate_title=alternate_title,
                        retrieved_at=self._utc_clock(),
                    )
        except OpenCriticSourceError as error:
            if self._on_rejection is not None:
                self._on_rejection(stage, error.diagnostic, error.value_kind)
            raise
        except TimeoutError:
            raise OpenCriticSourceError("opencritic_timeout") from None
        except (httpx.HTTPError, UnicodeError, ValueError, KeyError, TypeError):
            if self._on_rejection is not None:
                self._on_rejection(stage, "projection", "unknown")
            raise _invalid() from None

    async def _get(
        self,
        client: httpx.AsyncClient,
        path: str,
        params: dict[str, str] | None,
        byte_limit: int,
        timeout: float,
        deadline: float,
    ) -> Any:
        remaining = deadline - self._clock()
        if remaining <= 0:
            raise OpenCriticSourceError("opencritic_timeout")
        try:
            async with client.stream(
                "GET",
                BASE_URL + path,
                params=params,
                headers={
                    "X-RapidAPI-Host": HOST,
                    "X-RapidAPI-Key": self._key.get_secret_value(),
                    "Accept": "application/json",
                },
                timeout=min(timeout, remaining),
            ) as response:
                status = response.status_code
                if status in (401, 403):
                    raise OpenCriticSourceError("opencritic_permission")
                if status == 429:
                    raise OpenCriticSourceError("opencritic_rate_limited")
                if status >= 500:
                    raise OpenCriticSourceError("opencritic_upstream")
                if status != 200:
                    raise _invalid("http_status")
                data = bytearray()
                async for chunk in response.aiter_bytes():
                    data.extend(chunk)
                    if len(data) > byte_limit:
                        raise _invalid("response_bytes")
                return _read_json(bytes(data))
        except httpx.TimeoutException:
            raise OpenCriticSourceError("opencritic_timeout") from None
        except httpx.HTTPError:
            raise OpenCriticSourceError("opencritic_upstream") from None
