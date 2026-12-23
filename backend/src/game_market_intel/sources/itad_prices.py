"""Three fixed bounded ITAD HTTPX requests; raw responses remain process-local."""

from __future__ import annotations

import asyncio
import json
import time
import unicodedata
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, Literal

import httpx
from pydantic import SecretStr

from game_market_intel.sources.itad_projection import (
    ItadBinding,
    ItadOffer,
    ItadOmission,
    ItadSnapshot,
    as_object,
    invalid,
    project_offer,
    safe_url,
    valid_uuid,
)
from game_market_intel.sources.joint_native_bindings import NativePriceBinding
from game_market_intel.sources.native_game_record import NativeGameRecord
from game_market_intel.sources.source_title_aliases import retained_title_aliases
from game_market_intel.sources.steam_catalog_title import same_app_catalog_title

# Only for a managed lookup turn. The transport enforces each wire deadline
# independently of local authorization, durable registration and readback.
LOOKUP_NETWORK_SECONDS = 10.0
QUOTE_NETWORK_SECONDS = 6.0
LOOKUP_GROUP_SECONDS = LOOKUP_NETWORK_SECONDS + 2 * QUOTE_NETWORK_SECONDS + 12.0

type ItadErrorCategory = Literal[
    "itad_identity_mismatch",
    "itad_unavailable",
    "itad_permission",
    "itad_rate_limited",
    "itad_timeout",
    "itad_upstream",
    "itad_request_rejected",
    "itad_response_invalid",
]


@dataclass(repr=False)
class ItadSourceError(Exception):
    category: ItadErrorCategory
    binding_unverified: bool = False

    def __str__(self) -> str:
        return self.category

    def __repr__(self) -> str:
        return "ItadSourceError()"


def _title(value: str) -> str:
    # Only presentation separators: exact catalog/AppID checks precede this guard.
    # Keep every word, number and other symbol so editions and add-ons stay distinct.
    normalized = unicodedata.normalize("NFC", value).casefold()
    return " ".join(normalized.replace(":", " ").split())


def _number(value: str) -> Decimal:
    if len(value) > 32:
        raise invalid()
    result = Decimal(value)
    if not result.is_finite() or abs(result) > Decimal("1e20"):
        raise invalid()
    if not -12 <= int(result.as_tuple().exponent) <= 20:
        raise invalid()
    return result


def _integer(value: str) -> int:
    if len(value) > 20:
        raise invalid()
    return int(value)


def _constant(value: str) -> None:
    raise invalid()


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise invalid()
        result[key] = value
    return result


def json_text_with_bounded_depth(body: bytes) -> str:
    # Same pre-decoder lexical-depth pattern as BFF bounded configuration.
    text = body.decode("utf-8", "strict")
    depth = 0
    quoted = escaped = False
    for char in text:
        if quoted:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                quoted = False
        elif char == '"':
            quoted = True
        elif char in "[{":
            depth += 1
            if depth > 16:
                raise invalid()
        elif char in "]}":
            depth -= 1
    return text


def bounded_json(
    body: bytes,
    *,
    decimal_parser: Callable[[str], Decimal] = _number,
    maximum_items: int = 128,
    maximum_nodes: int = 4096,
    maximum_string_characters: int = 4096,
    discard_oversized_row_text: tuple[str, str] | None = None,
) -> Any:
    # Explicit source projections opt in; old consumers retain their exact caps.
    if (
        type(maximum_items) is not int
        or type(maximum_nodes) is not int
        or type(maximum_string_characters) is not int
        or not 1 <= maximum_items <= 512
        or not 1 <= maximum_nodes <= 32768
        or not 1 <= maximum_string_characters <= 262144
    ):
        raise invalid()
    result = json.loads(
        json_text_with_bounded_depth(body),
        parse_float=decimal_parser,
        parse_int=_integer,
        parse_constant=_constant,
        object_pairs_hook=_unique,
    )
    if discard_oversized_row_text is not None and isinstance(result, dict):
        array_key, text_key = discard_oversized_row_text
        rows = result.get(array_key)
        if isinstance(rows, list) and len(rows) <= maximum_items:
            for row in rows:
                if not isinstance(row, dict):
                    continue
                value = row.get(text_key)
                if isinstance(value, str) and len(value) > maximum_string_characters:
                    # Validate Unicode. The missing text still counts as one node.
                    value.encode("utf-8")
                    row[text_key] = None
    pending = [result]
    nodes = 0
    while pending:
        item = pending.pop()
        nodes += 1
        if nodes > maximum_nodes:
            raise invalid()
        if type(item) is dict:
            if len(item) > 128:
                raise invalid()
            pending.extend(item.keys())
            pending.extend(item.values())
        elif type(item) is list:
            if len(item) > maximum_items:
                raise invalid()
            pending.extend(item)
        elif type(item) is str:
            if (
                len(item) > maximum_string_characters
                or len(item.encode("utf-8")) > maximum_string_characters * 4
            ):
                raise invalid()
    return result


class ItadPriceSource:
    """Hook observes send attempts only, never receipt, billing or full audit."""

    def __init__(
        self,
        key: SecretStr,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        on_request: Callable[[httpx.Request], Awaitable[None]] | None = None,
        on_response: Callable[[str, int, int], None] | None = None,
        on_projection: Callable[[int, tuple[ItadOmission, ...]], None] | None = None,
        utc_clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        clock: Callable[[], float] = time.monotonic,
        before_stage: Callable[[float, float], Awaitable[None]] | None = None,
    ) -> None:
        self._before_stage = before_stage
        if type(key) is not SecretStr or not key.get_secret_value().strip():
            raise invalid()
        self._key = key
        self._transport, self._on_request = transport, on_request
        self._on_response = on_response
        self._on_projection = on_projection
        self._utc_clock, self._clock = utc_clock, clock

    def __repr__(self) -> str:
        return "ItadPriceSource()"

    async def inspect_record(self, identity: str) -> NativeGameRecord:
        """Read one catalog entry without offers or another source."""
        try:
            valid_uuid(identity)
            deadline = self._clock() + 6.0
            async with asyncio.timeout(6.0):
                async with httpx.AsyncClient(
                    transport=self._transport, trust_env=False, follow_redirects=False
                ) as client:
                    info = as_object(
                        await self._request(
                            client,
                            "GET",
                            "/games/info/v2",
                            {"id": identity},
                            None,
                            262144,
                            6.0,
                            deadline,
                        )
                    )
            if info.get("id") != identity or info.get("type") != "game":
                raise ItadSourceError("itad_identity_mismatch")
            return NativeGameRecord(
                provider="itad",
                provider_id=identity,
                title=info["title"],
                source_url=safe_url(as_object(info["urls"])["game"]),
                steam_app_id=info.get("appid"),
            )
        except ItadSourceError:
            raise
        except (TimeoutError, httpx.TimeoutException):
            raise ItadSourceError("itad_timeout") from None
        except httpx.HTTPError:
            raise ItadSourceError("itad_upstream") from None
        except (ValueError, TypeError, KeyError, OverflowError):
            raise ItadSourceError("itad_response_invalid") from None

    async def acquire(
        self,
        *,
        igdb_id: int | None,
        steam_app_id: int | None,
        title: str,
        revision: int,
        expected_itad_id: str | None = None,
        allow_addon: bool = False,
        alternate_title: str | None = None,
        verified_title_aliases: tuple[str, ...] = (),
        reconcile_steam_catalog_title: bool = False,
    ) -> ItadSnapshot:
        if (
            steam_app_id is not None
            and (type(steam_app_id) is not int or not 0 < steam_app_id <= 4_294_967_295)
        ) or (
            steam_app_id is None and (igdb_id is not None or expected_itad_id is None)
        ):
            raise ItadSourceError("itad_identity_mismatch")
        if expected_itad_id is not None:
            try:
                valid_uuid(expected_itad_id)
            except ValueError:
                raise ItadSourceError("itad_identity_mismatch") from None
        if verified_title_aliases and (
            steam_app_id is None
            or retained_title_aliases(verified_title_aliases) != verified_title_aliases
        ):
            raise ItadSourceError("itad_identity_mismatch")
        managed = self._before_stage is not None
        if managed and (igdb_id is not None or expected_itad_id is not None):
            raise ItadSourceError("itad_request_rejected")
        group_seconds = LOOKUP_GROUP_SECONDS if managed else 18.0
        deadline = self._clock() + group_seconds
        try:
            async with asyncio.timeout(group_seconds):
                async with httpx.AsyncClient(
                    transport=self._transport,
                    trust_env=False,
                    follow_redirects=False,
                    event_hooks={"request": [self._on_request]}
                    if self._on_request
                    else None,
                ) as client:
                    game: dict[str, Any] | None = None
                    if igdb_id is None and expected_itad_id is not None:
                        # A previously verified native ID does not need a second
                        # supplier's catalog or a repeated AppID lookup.
                        identity = valid_uuid(expected_itad_id)
                    else:
                        lookup = as_object(
                            await self._request(
                                client,
                                "GET",
                                "/games/lookup/v1",
                                {"appid": str(steam_app_id)},
                                None,
                                65536,
                                LOOKUP_NETWORK_SECONDS if managed else 4.0,
                                deadline,
                            )
                        )
                        if lookup.get("found") is False:
                            raise ItadSourceError("itad_unavailable")
                        if lookup.get("found") is not True:
                            raise invalid()
                        game = as_object(lookup["game"])
                        identity = valid_uuid(game["id"])
                        if (
                            expected_itad_id is not None
                            and identity != expected_itad_id
                        ):
                            raise ItadSourceError("itad_identity_mismatch")
                    info = as_object(
                        await self._request(
                            client,
                            "GET",
                            "/games/info/v2",
                            {"id": identity},
                            None,
                            262144,
                            6.0,
                            deadline,
                        )
                    )
                    if any(
                        info.get(field) is None
                        for field in (
                            ("id", "appid", "type", "title")
                            if steam_app_id is not None and igdb_id is not None
                            else ("id", "type", "title")
                        )
                    ):
                        raise ItadSourceError(
                            "itad_identity_mismatch", binding_unverified=True
                        )
                    # Keep each strict identity check distinct in finite code-location
                    # diagnostics; never log the provider values themselves.
                    if info.get("id") != identity:
                        raise ItadSourceError("itad_identity_mismatch")
                    if (
                        steam_app_id is not None
                        and (igdb_id is not None or info.get("appid") is not None)
                        and (
                            type(info.get("appid")) is not int
                            or info["appid"] != steam_app_id
                        )
                    ):
                        raise ItadSourceError("itad_identity_mismatch")
                    if info.get("type") not in (
                        ("game", "dlc") if allow_addon else ("game",)
                    ):
                        raise ItadSourceError("itad_identity_mismatch")
                    # Aliases belong to the already verified Steam AppID. An exact
                    # detail AppID is required even for a neutral discovery entry.
                    # Lookup and detail must still name the same exact title.
                    titles = {_title(title)}
                    if (
                        verified_title_aliases
                        and type(info.get("appid")) is int
                        and info["appid"] == steam_app_id
                    ):
                        titles.update(_title(alias) for alias in verified_title_aliases)
                    if alternate_title is not None:
                        if not 1 <= len(alternate_title) <= 180:
                            raise ItadSourceError("itad_identity_mismatch")
                        titles.add(_title(alternate_title))
                    native_title = (
                        reconcile_steam_catalog_title
                        and not allow_addon
                        and game is not None
                        and type(info.get("appid")) is int
                        and info["appid"] == steam_app_id
                        and info.get("type") == "game"
                        and type(info.get("title")) is str
                        and same_app_catalog_title(info["title"], title)
                    )
                    if type(info.get("title")) is not str or (
                        _title(info["title"]) not in titles and not native_title
                    ):
                        raise ItadSourceError("itad_identity_mismatch")
                    if game is not None and (
                        type(game.get("title")) is not str
                        or _title(game["title"]) != _title(info["title"])
                    ):
                        raise ItadSourceError("itad_identity_mismatch")
                    canonical_url = safe_url(as_object(info["urls"])["game"])
                    data = await self._request(
                        client,
                        "POST",
                        "/games/prices/v3",
                        {
                            "country": "US",
                            "shops": "61,35",
                            "capacity": "2",
                            "deals": "false",
                            "vouchers": "false",
                        },
                        [identity],
                        131072,
                        6.0,
                        deadline,
                    )
                    if type(data) is not list or len(data) != 1:
                        raise invalid()
                    row = as_object(data[0])
                    if row.get("id") != identity:
                        raise ItadSourceError("itad_identity_mismatch")
                    deals = row["deals"]
                    if type(deals) is not list or len(deals) > 2:
                        raise invalid()
                    now = self._utc_clock()
                    projected = [project_offer(d, now) for d in deals]
                    offers = tuple(p for p in projected if isinstance(p, ItadOffer))
                    omissions = tuple(
                        p for p in projected if isinstance(p, ItadOmission)
                    )
                    if self._on_projection is not None:
                        self._on_projection(len(offers), omissions)
                    if not offers:
                        raise ItadSourceError("itad_unavailable")
                    binding: ItadBinding | NativePriceBinding
                    if igdb_id is not None:
                        if steam_app_id is None:
                            raise ItadSourceError("itad_identity_mismatch")
                        binding = ItadBinding(
                            igdb_id=igdb_id,
                            steam_app_id=steam_app_id,
                            itad_id=identity,
                            selection_revision=revision,
                        )
                    else:
                        native_steam = (
                            steam_app_id if info.get("appid") is not None else None
                        )
                        binding = NativePriceBinding(
                            native_identity="steam" if native_steam else "provider",
                            steam_app_id=native_steam,
                            itad_id=identity,
                            selection_revision=revision,
                        )
                    result = ItadSnapshot(
                        binding=binding,
                        title=info["title"],
                        canonical_url=canonical_url,
                        retrieved_at=now,
                        offers=offers,
                        omissions=omissions,
                        coverage="complete" if len(offers) == 2 else "partial",
                    )
                    if self._clock() >= deadline:
                        raise ItadSourceError("itad_timeout")
                    return result
        except ItadSourceError:
            raise
        except (TimeoutError, httpx.TimeoutException):
            raise ItadSourceError("itad_timeout") from None
        except httpx.HTTPError:
            raise ItadSourceError("itad_upstream") from None
        except (ValueError, TypeError, KeyError, OverflowError):
            raise ItadSourceError("itad_response_invalid") from None

    async def _request(
        self,
        client: httpx.AsyncClient,
        method: str,
        path: str,
        params: dict[str, str],
        body: list[str] | None,
        cap: int,
        seconds: float,
        deadline: float,
    ) -> Any:
        # With a managed transport this call includes local work on both sides
        # of the exchange. The inner transport starts the network-only timer.
        started = self._clock()
        if self._before_stage is not None:
            await self._before_stage(seconds, deadline)
            stage_deadline = deadline
            remaining = stage_deadline - self._clock()
        else:
            stage_deadline = min(started + seconds, deadline)
            remaining = stage_deadline - started
        if remaining <= 0:
            raise ItadSourceError("itad_timeout")
        async with asyncio.timeout(remaining):
            async with client.stream(
                method,
                "https://api.isthereanydeal.com" + path,
                params=params,
                json=body,
                headers={"ITAD-API-Key": self._key.get_secret_value()},
                timeout=min(seconds, remaining),
            ) as response:
                status = response.status_code
                if status in (401, 403):
                    raise ItadSourceError("itad_permission")
                if status == 429:
                    raise ItadSourceError("itad_rate_limited")
                if status == 404:
                    raise ItadSourceError("itad_unavailable")
                if status >= 500:
                    raise ItadSourceError("itad_upstream")
                if status != 200:
                    raise ItadSourceError("itad_response_invalid")
                chunks = bytearray()
                async for chunk in response.aiter_bytes(chunk_size=8192):
                    if len(chunks) + len(chunk) > cap:
                        raise invalid()
                    chunks.extend(chunk)
                result = bounded_json(bytes(chunks))
                finished = self._clock()
                if finished >= stage_deadline:
                    raise ItadSourceError("itad_timeout")
                if self._on_response is not None:
                    category = {
                        "/games/lookup/v1": "itad.lookup",
                        "/games/info/v2": "itad.info",
                        "/games/prices/v3": "itad.prices",
                    }[path]
                    self._on_response(
                        category, len(chunks), max(0, int((finished - started) * 1000))
                    )
                return result
