"""Guarded source service for one confirmed Steam Store product page."""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal

from game_market_intel.identity.models import (
    normalize_bounded_text,
)
from game_market_intel.sources.native_game_record import NativeGameRecord
from game_market_intel.sources.steam_store_html import (
    TITLE_BYTES,
    TITLE_SCALARS,
    UINT32_MAX,
    SteamStoreHtmlProjectionError,
    SteamStoreProductPageProjectionV1,
    project_steam_store_html,
)
from game_market_intel.sources.steam_store_redirect import (
    classify_steam_store_redirect,
)
from game_market_intel.sources.steam_store_transport import (
    SteamStoreTransport,
    SteamStoreTransportResponseError,
    SteamStoreTransportTimeoutError,
    SteamStoreTransportUpstreamError,
)

SteamStoreSourceErrorCategory = Literal[
    "research_report_input",
    "research_report_busy",
    "source_identity_mismatch",
    "source_timeout",
    "source_age_gate_required",
    "source_redirect_rejected",
    "source_unavailable",
    "source_rate_limited",
    "source_http_status",
    "source_response_too_large",
    "source_content_type",
    "source_content_encoding",
    "source_utf8_invalid",
    "source_structure_changed",
    "source_parser_contract",
]


@dataclass(frozen=True)
class SteamStoreProductPageError(Exception):
    category: SteamStoreSourceErrorCategory
    message: str
    status_code: int
    field: str | None = None


class SteamStoreProductPageService:
    """Own one active source boundary and publish only a typed projection."""

    def __init__(
        self,
        transport: SteamStoreTransport,
        *,
        utc_clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        include_purchase_options: bool = False,
        include_official_site: bool = False,
        include_http_candidates: bool = False,
    ) -> None:
        self._include_http_candidates = include_http_candidates
        self._include_official_site = include_official_site
        self._transport = transport
        self._utc_clock = utc_clock
        self._include_purchase_options = include_purchase_options
        self._active_guard = threading.Lock()

    async def inspect_record(self, steam_app_id: int) -> NativeGameRecord:
        """Read the exact source identity without claiming a cross-game match."""
        projection = await self._acquire(steam_app_id, None)
        return NativeGameRecord(
            provider="steam_store",
            provider_id=str(steam_app_id),
            title=projection.validated_title,
            source_url=f"https://store.steampowered.com/app/{steam_app_id}/",
            steam_app_id=steam_app_id,
            game_type="unknown",
        )

    async def acquire(
        self,
        steam_app_id: int,
        expected_title: str,
        *,
        allow_title_case_variants: bool = False,
        verified_title_aliases: tuple[str, ...] = (),
    ) -> SteamStoreProductPageProjectionV1:
        if expected_title is None:
            raise SteamStoreProductPageError(
                "research_report_input", "A confirmed Steam title is required.", 400
            )
        return await self._acquire(
            steam_app_id,
            expected_title,
            allow_title_case_variants=allow_title_case_variants,
            verified_title_aliases=verified_title_aliases,
        )

    async def _acquire(
        self,
        steam_app_id: int,
        expected_title: str | None,
        *,
        allow_title_case_variants: bool = False,
        verified_title_aliases: tuple[str, ...] = (),
    ) -> SteamStoreProductPageProjectionV1:
        if type(steam_app_id) is not int or not 1 <= steam_app_id <= UINT32_MAX:
            raise SteamStoreProductPageError(
                "research_report_input",
                "The confirmed Steam AppID must be a positive uint32 integer.",
                400,
            )
        try:
            normalized_title = (
                normalize_bounded_text(
                    expected_title,
                    minimum_scalars=1,
                    maximum_scalars=TITLE_SCALARS,
                    maximum_bytes=TITLE_BYTES,
                )
                if expected_title is not None
                else None
            )
        except ValueError:
            raise SteamStoreProductPageError(
                "research_report_input",
                "The confirmed Steam display title is outside its bounded contract.",
                400,
            ) from None
        if not self._active_guard.acquire(blocking=False):
            raise SteamStoreProductPageError(
                "research_report_busy",
                "Another Steam Store report source run is active.",
                409,
            )
        try:
            try:
                response = await self._transport.fetch_product_page(steam_app_id)
            except SteamStoreTransportTimeoutError:
                raise SteamStoreProductPageError(
                    "source_timeout",
                    "The bounded Steam Store request exceeded its timeout. No retry "
                    "was attempted.",
                    504,
                ) from None
            except SteamStoreTransportResponseError as exc:
                message = {
                    "source_response_too_large": (
                        "The Steam Store response violated its exact byte bound."
                    ),
                    "source_content_type": (
                        "The Steam Store response used an unexpected content type."
                    ),
                    "source_content_encoding": (
                        "The Steam Store response used an unsupported encoding."
                    ),
                }[exc.category]
                raise SteamStoreProductPageError(exc.category, message, 502) from None
            except SteamStoreTransportUpstreamError:
                raise SteamStoreProductPageError(
                    "source_http_status",
                    "The Steam Store request failed safely before a trusted response.",
                    502,
                ) from None
            status = response.status_code
            if 300 <= status <= 399:
                redirect_category = classify_steam_store_redirect(
                    status,
                    response.location_headers,
                    steam_app_id,
                )
                if redirect_category == "source_age_gate_required":
                    raise SteamStoreProductPageError(
                        "source_age_gate_required",
                        "Steam requires user-completed age verification in a normal "
                        "browser. No redirect was followed and no challenge was "
                        "automated.",
                        409,
                    )
                raise SteamStoreProductPageError(
                    "source_redirect_rejected",
                    "The Steam Store response attempted a redirect; no redirect was "
                    "followed.",
                    502,
                )
            if status in {404, 410}:
                raise SteamStoreProductPageError(
                    "source_unavailable",
                    "The confirmed Steam Store product page was unavailable.",
                    502,
                )
            if status == 429:
                raise SteamStoreProductPageError(
                    "source_rate_limited",
                    "Steam Store rate-limited the bounded request. No retry was "
                    "attempted.",
                    429,
                )
            if status != 200:
                raise SteamStoreProductPageError(
                    "source_http_status",
                    "Steam Store returned an unsuccessful HTTP status. No retry was "
                    "attempted.",
                    502,
                )
            raw_body = response.body
            del response
            try:
                source_text = raw_body.decode("utf-8", "strict")
            except UnicodeDecodeError:
                raise SteamStoreProductPageError(
                    "source_utf8_invalid",
                    "The Steam Store response was not strict UTF-8.",
                    502,
                ) from None
            del raw_body
            try:
                projection = project_steam_store_html(
                    source_text,
                    steam_app_id=steam_app_id,
                    expected_title=normalized_title,
                    retrieved_at=self._utc_clock(),
                    allow_title_case_variants=allow_title_case_variants,
                    verified_title_aliases=verified_title_aliases,
                    include_purchase_options=self._include_purchase_options,
                    include_official_site=self._include_official_site,
                    include_http_candidates=self._include_http_candidates,
                )
            except SteamStoreHtmlProjectionError as exc:
                raise SteamStoreProductPageError(
                    exc.category,
                    exc.message,
                    409 if exc.category == "source_identity_mismatch" else 502,
                    exc.field,
                ) from None
            finally:
                del source_text
            return projection
        finally:
            self._active_guard.release()
