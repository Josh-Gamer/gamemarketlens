"""Bounded Steam User Reviews transport, validation, and private projection."""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
import time
import unicodedata
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Literal, Protocol
from urllib.parse import urlencode

import httpx

from game_market_intel.sources.steam_store_html import UINT32_MAX

STEAM_REVIEWS_HOST = "store.steampowered.com"
STEAM_REVIEWS_PROJECTION_SCHEMA: Literal["steam_user_review_stratum_v1"] = (
    "steam_user_review_stratum_v1"
)
STEAM_REVIEWS_MAX_RESPONSE_BYTES = 524_288
STEAM_REVIEWS_REQUEST_TIMEOUT_SECONDS = 10.0
STEAM_REVIEWS_STAGE_TIMEOUT_SECONDS = 40.0
STEAM_REVIEWS_MAX_RECEIVED_ITEMS = 20
STEAM_REVIEWS_MAX_PROJECTED_ITEMS = 4
STEAM_REVIEW_RECEIVE_SCALARS = 8_000
STEAM_REVIEW_RECEIVE_BYTES = 32_000
STEAM_REVIEW_ELIGIBLE_MIN_SCALARS = 20
STEAM_REVIEW_ELIGIBLE_MAX_SCALARS = 800
STEAM_REVIEW_ELIGIBLE_MAX_BYTES = 3_200
STEAM_REVIEW_SEGMENT_MAX_SCALARS = 7_500
STEAM_REVIEW_SEGMENT_MAX_BYTES = 30_000
STEAM_REVIEWS_USER_AGENT = (
    "GameMarketIntelligenceAgent/0.1 "
    "(+https://github.com/Josh-Gamer/game-market-intelligence-agent)"
)
STEAM_REVIEWS_HEADERS = {
    "Accept": "application/json",
    "Accept-Encoding": "identity",
    "User-Agent": STEAM_REVIEWS_USER_AGENT,
}
# Observed supplier notice, not player-authored feedback. Do not keyword-filter
# ordinary reviews that discuss moderation or quote this notice with commentary.
_MODERATION_PLACEHOLDER = (
    "this review has been automatically flagged for containing potentially harmful "
    "content and the review text has been hidden as a result."
)
STEAM_REVIEWS_TIMEOUT = httpx.Timeout(10.0)

SteamReviewLanguage = Literal["english", "schinese"]
SteamReviewPolarity = Literal["positive", "negative"]
SteamReviewProtocol = Literal["store_v1", "web_api_v1"]
SteamReviewPairStatus = Literal["collected", "source_unavailable"]
STEAM_REVIEWS_WEB_API = (
    "https://api.steampowered.com/IUserReviewsService/GetAppReviews/v1/"
)
SteamUserReviewExpectedFailureCategory = Literal[
    "request_timeout",
    "request_transport",
    "upstream_status",
    "response_contract",
    "projection_contract",
]
SteamUserReviewResponseContractSubstage = Literal[
    "response_headers",
    "response_body_bounds",
    "json_envelope",
    "review_item_shape",
    "review_language_or_polarity",
    "review_timestamp",
    "review_text_bounds",
]
SteamUserReviewResponseContractReason = Literal[
    "content_encoding",
    "content_type_media",
    "content_type_parameters",
    "content_length_syntax",
    "content_length_declared_limit",
    "streamed_body_limit",
    "response_body_type",
    "response_body_limit",
    "content_length_mismatch",
    "utf8_decode",
    "json_syntax",
    "duplicate_json_key",
    "non_finite_json_number",
    "top_level_object",
    "success_field",
    "reviews_array",
    "received_item_limit",
    "cursor_shape",
    "query_summary_shape",
    "returned_count",
    "review_item_object",
    "required_fields",
    "auxiliary_flag_types",
    "language_type_or_value",
    "polarity_type_or_value",
    "created_timestamp",
    "updated_timestamp",
    "timestamp_conversion",
    "review_text_type",
    "review_text_utf8",
    "review_text_scalar_limit",
    "review_text_byte_limit",
]
ReviewCancelProbe = Callable[[], Awaitable[bool]]

_LANGUAGES: tuple[SteamReviewLanguage, ...] = ("english", "schinese")
_POLARITIES: tuple[SteamReviewPolarity, ...] = ("positive", "negative")
_DISPLAY_LANGUAGE: Mapping[SteamReviewLanguage, str] = {
    "english": "English",
    "schinese": "Simplified Chinese",
}
_UNICODE_WHITESPACE = re.compile(r"\s+", re.UNICODE)
_URL = re.compile(r"(?:https?://|www\.)\S+", re.IGNORECASE)
_EXPECTED_FAILURE_CATEGORIES: tuple[SteamUserReviewExpectedFailureCategory, ...] = (
    "request_timeout",
    "request_transport",
    "upstream_status",
    "response_contract",
    "projection_contract",
)
_RESPONSE_CONTRACT_SUBSTAGE_BY_REASON: Mapping[
    SteamUserReviewResponseContractReason, SteamUserReviewResponseContractSubstage
] = {
    "content_encoding": "response_headers",
    "content_type_media": "response_headers",
    "content_type_parameters": "response_headers",
    "content_length_syntax": "response_headers",
    "content_length_declared_limit": "response_body_bounds",
    "streamed_body_limit": "response_body_bounds",
    "response_body_type": "response_body_bounds",
    "response_body_limit": "response_body_bounds",
    "content_length_mismatch": "response_body_bounds",
    "utf8_decode": "json_envelope",
    "json_syntax": "json_envelope",
    "duplicate_json_key": "json_envelope",
    "non_finite_json_number": "json_envelope",
    "top_level_object": "json_envelope",
    "success_field": "json_envelope",
    "reviews_array": "json_envelope",
    "received_item_limit": "json_envelope",
    "cursor_shape": "json_envelope",
    "query_summary_shape": "json_envelope",
    "returned_count": "json_envelope",
    "review_item_object": "review_item_shape",
    "required_fields": "review_item_shape",
    "auxiliary_flag_types": "review_item_shape",
    "language_type_or_value": "review_language_or_polarity",
    "polarity_type_or_value": "review_language_or_polarity",
    "created_timestamp": "review_timestamp",
    "updated_timestamp": "review_timestamp",
    "timestamp_conversion": "review_timestamp",
    "review_text_type": "review_text_bounds",
    "review_text_utf8": "review_text_bounds",
    "review_text_scalar_limit": "review_text_bounds",
    "review_text_byte_limit": "review_text_bounds",
}
_EXPECTED_FAILURE_MESSAGE = "The bounded Steam Reviews source failed safely."


class SteamUserReviewsError(Exception):
    """Base class for bounded Steam Reviews source outcomes."""


@dataclass(frozen=True, slots=True, init=False)
class SteamUserReviewResponseContractDiagnostic:
    """Process-memory-only closed classification for one rejected response."""

    substage: SteamUserReviewResponseContractSubstage
    reason: SteamUserReviewResponseContractReason = field(repr=False)

    def __init__(self, reason: SteamUserReviewResponseContractReason) -> None:
        substage = _RESPONSE_CONTRACT_SUBSTAGE_BY_REASON.get(reason)
        if substage is None:
            raise ValueError("Steam Reviews response-contract reason is invalid.")
        object.__setattr__(self, "substage", substage)
        object.__setattr__(self, "reason", reason)


class SteamUserReviewExpectedFailure(SteamUserReviewsError):
    """One classified expected source failure with no provider-derived detail."""

    def __init__(
        self,
        category: SteamUserReviewExpectedFailureCategory,
        *,
        response_contract_diagnostic: (
            SteamUserReviewResponseContractDiagnostic | None
        ) = None,
    ) -> None:
        if category not in _EXPECTED_FAILURE_CATEGORIES:
            raise ValueError("Steam Reviews failure category is invalid.")
        if (category == "response_contract") != (
            response_contract_diagnostic is not None
        ):
            raise ValueError("Steam Reviews response-contract diagnostic is invalid.")
        self.category = category
        self.response_contract_diagnostic = response_contract_diagnostic
        super().__init__(_EXPECTED_FAILURE_MESSAGE)

    @classmethod
    def for_response_contract(
        cls, reason: SteamUserReviewResponseContractReason
    ) -> SteamUserReviewExpectedFailure:
        return cls(
            "response_contract",
            response_contract_diagnostic=(
                SteamUserReviewResponseContractDiagnostic(reason)
            ),
        )


class SteamUserReviewsCancelled(SteamUserReviewsError):
    """The request disconnected; deadline subclasses remain separately typed."""


class SteamUserReviewsTimeout(SteamUserReviewsCancelled, TimeoutError):
    """Only the source deadline elapsed; this is not a user cancellation."""


@dataclass(frozen=True)
class SteamUserReviewsHttpResponse:
    status_code: int
    content_type: str | None
    content_encoding: str | None
    content_length: str | None
    body: bytes = field(repr=False)
    # Assigned by our transport, never taken from the supplier's JSON.
    protocol: SteamReviewProtocol = "store_v1"


class SteamUserReviewsTransport(Protocol):
    async def fetch_reviews(
        self,
        steam_app_id: int,
        language: SteamReviewLanguage,
        polarity: SteamReviewPolarity,
    ) -> SteamUserReviewsHttpResponse: ...


class HttpxSteamUserReviewsTransport:
    """No-generic-URL adapter for the four approved Steam review requests."""

    def __init__(
        self,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        request_hook: (
            Callable[[SteamReviewLanguage, SteamReviewPolarity], Awaitable[None]] | None
        ) = None,
        protocol: SteamReviewProtocol = "store_v1",
    ) -> None:
        if protocol not in ("store_v1", "web_api_v1"):
            raise ValueError("Unknown Steam Reviews protocol.")
        self._transport = transport
        self._request_hook = request_hook
        self._protocol = protocol

    async def fetch_reviews(
        self,
        steam_app_id: int,
        language: SteamReviewLanguage,
        polarity: SteamReviewPolarity,
    ) -> SteamUserReviewsHttpResponse:
        _validate_request_identity(steam_app_id, language, polarity)
        failure_category: Literal["request_timeout", "request_transport"] | None = None
        try:
            return await asyncio.wait_for(
                self._fetch_reviews(steam_app_id, language, polarity),
                timeout=STEAM_REVIEWS_REQUEST_TIMEOUT_SECONDS,
            )
        except SteamUserReviewsError:
            raise
        except (TimeoutError, httpx.TimeoutException):
            failure_category = "request_timeout"
        except httpx.HTTPError:
            failure_category = "request_transport"
        if failure_category is None:
            raise RuntimeError("Steam Reviews transport classification is incomplete.")
        raise SteamUserReviewExpectedFailure(failure_category) from None

    async def _fetch_reviews(
        self,
        steam_app_id: int,
        language: SteamReviewLanguage,
        polarity: SteamReviewPolarity,
    ) -> SteamUserReviewsHttpResponse:
        url = steam_reviews_request_url(
            steam_app_id, language, polarity, protocol=self._protocol
        )
        transport = self._transport or httpx.AsyncHTTPTransport(retries=0)

        async def observe(request: httpx.Request) -> None:
            # Identity/enums were validated before client construction. The hook
            # records this trusted call's stratum, never request-derived content.
            if self._request_hook is not None:
                try:
                    await self._request_hook(language, polarity)
                except Exception:
                    raise SteamUserReviewsError(
                        "Steam Reviews observation failed safely."
                    ) from None

        async with httpx.AsyncClient(
            transport=transport,
            follow_redirects=False,
            trust_env=False,
            timeout=STEAM_REVIEWS_TIMEOUT,
            headers=STEAM_REVIEWS_HEADERS,
            cookies=None,
            auth=None,
            event_hooks={"request": [observe]},
        ) as client:
            async with client.stream("GET", url) as response:
                content_type = response.headers.get("Content-Type")
                content_encoding = response.headers.get("Content-Encoding")
                content_length = response.headers.get("Content-Length")
                if response.status_code != 200:
                    return SteamUserReviewsHttpResponse(
                        status_code=response.status_code,
                        content_type=content_type,
                        content_encoding=content_encoding,
                        content_length=content_length,
                        body=b"",
                        protocol=self._protocol,
                    )
                _validate_response_headers(
                    content_type, content_encoding, content_length
                )
                chunks: list[bytes] = []
                received = 0
                async for chunk in response.aiter_raw():
                    received += len(chunk)
                    if received > STEAM_REVIEWS_MAX_RESPONSE_BYTES:
                        raise SteamUserReviewExpectedFailure.for_response_contract(
                            "streamed_body_limit"
                        )
                    chunks.append(chunk)
                if content_length is not None and received != int(content_length, 10):
                    raise SteamUserReviewExpectedFailure.for_response_contract(
                        "content_length_mismatch"
                    )
                return SteamUserReviewsHttpResponse(
                    status_code=200,
                    content_type=content_type,
                    content_encoding=content_encoding,
                    content_length=content_length,
                    body=b"".join(chunks),
                    protocol=self._protocol,
                )


@dataclass(frozen=True)
class SteamUserReviewItemProjection:
    locator: str
    text: str = field(repr=False)
    normalized_text_sha256: str
    timestamp_created: datetime
    timestamp_updated: datetime
    steam_purchase: bool
    received_for_free: bool
    written_during_early_access: bool

    def canonical_dict(self) -> dict[str, object]:
        return {
            "locator": self.locator,
            "normalized_text_sha256": self.normalized_text_sha256,
            "received_for_free": self.received_for_free,
            "review": self.text,
            "steam_purchase": self.steam_purchase,
            "timestamp_created": _utc_text(self.timestamp_created),
            "timestamp_updated": _utc_text(self.timestamp_updated),
            "written_during_early_access": self.written_during_early_access,
        }


@dataclass(frozen=True, slots=True)
class _ValidatedSteamUserReviewItem:
    """Structurally valid provider item awaiting exact stratum identity gating."""

    language: str = field(repr=False)
    review: str = field(repr=False)
    timestamp_created: datetime = field(repr=False)
    timestamp_updated: datetime = field(repr=False)
    voted_up: bool = field(repr=False)
    steam_purchase: bool = field(repr=False)
    received_for_free: bool = field(repr=False)
    written_during_early_access: bool = field(repr=False)


@dataclass(frozen=True)
class SteamUserReviewStratumCounts:
    received_count: int
    language_or_polarity_mismatch_omitted_count: int = field(repr=False)
    eligible_count: int
    projected_count: int
    duplicate_omitted_count: int
    unsafe_omitted_count: int
    short_omitted_count: int
    overlong_omitted_count: int
    segment_bound_omitted_count: int
    steam_purchase_projected_count: int
    received_for_free_projected_count: int
    early_access_projected_count: int
    oldest_projected_at: datetime | None
    newest_projected_at: datetime | None

    def __post_init__(self) -> None:
        bounded_counts = (
            self.received_count,
            self.language_or_polarity_mismatch_omitted_count,
            self.eligible_count,
            self.projected_count,
            self.duplicate_omitted_count,
            self.unsafe_omitted_count,
            self.short_omitted_count,
            self.overlong_omitted_count,
            self.segment_bound_omitted_count,
            self.steam_purchase_projected_count,
            self.received_for_free_projected_count,
            self.early_access_projected_count,
        )
        if any(
            type(value) is not int or not 0 <= value <= STEAM_REVIEWS_MAX_RECEIVED_ITEMS
            for value in bounded_counts
        ):
            raise ValueError("Steam Reviews stratum counts are invalid.")
        if (
            self.projected_count > STEAM_REVIEWS_MAX_PROJECTED_ITEMS
            or self.received_count
            != self.language_or_polarity_mismatch_omitted_count
            + self.short_omitted_count
            + self.overlong_omitted_count
            + self.unsafe_omitted_count
            + self.duplicate_omitted_count
            + self.eligible_count
            or self.eligible_count
            != self.projected_count + self.segment_bound_omitted_count
            or any(
                value > self.projected_count
                for value in (
                    self.steam_purchase_projected_count,
                    self.received_for_free_projected_count,
                    self.early_access_projected_count,
                )
            )
        ):
            raise ValueError("Steam Reviews stratum count accounting is invalid.")


@dataclass(frozen=True)
class SteamUserReviewStratumProjectionV1:
    """Process-local aggregate projection; review prose is private and bounded."""

    schema_version: Literal["steam_user_review_stratum_v1"]
    steam_app_id: int
    language_code: SteamReviewLanguage
    display_language: str
    polarity: SteamReviewPolarity
    endpoint: str
    request_url: str
    retrieved_at: datetime
    counts: SteamUserReviewStratumCounts
    items: tuple[SteamUserReviewItemProjection, ...] = field(repr=False)

    def canonical_dict(self) -> dict[str, object]:
        return {
            "counts": _counts_dict(self.counts),
            "display_language": self.display_language,
            "endpoint": self.endpoint,
            "items": [item.canonical_dict() for item in self.items],
            "language_code": self.language_code,
            "polarity": self.polarity,
            "request_url": self.request_url,
            "schema_version": self.schema_version,
            "steam_app_id": self.steam_app_id,
        }

    def canonical_content_text(self) -> str:
        value = json.dumps(
            self.canonical_dict(),
            ensure_ascii=False,
            allow_nan=False,
            sort_keys=True,
            separators=(",", ":"),
        )
        if (
            len(value) > STEAM_REVIEW_SEGMENT_MAX_SCALARS
            or len(value.encode("utf-8", "strict")) > STEAM_REVIEW_SEGMENT_MAX_BYTES
        ):
            raise SteamUserReviewExpectedFailure("projection_contract")
        return value


@dataclass(frozen=True)
class SteamUserReviewPairFailure:
    language_code: SteamReviewLanguage
    failed_polarity: SteamReviewPolarity
    category: SteamUserReviewExpectedFailureCategory
    response_contract_diagnostic: SteamUserReviewResponseContractDiagnostic | None = (
        field(default=None, repr=False)
    )

    def __post_init__(self) -> None:
        if (
            self.language_code not in _LANGUAGES
            or self.failed_polarity not in _POLARITIES
            or self.category not in _EXPECTED_FAILURE_CATEGORIES
            or (self.category == "response_contract")
            != (self.response_contract_diagnostic is not None)
        ):
            raise ValueError("Steam Reviews pair failure is invalid.")

    @classmethod
    def for_response_contract(
        cls,
        language_code: SteamReviewLanguage,
        failed_polarity: SteamReviewPolarity,
        reason: SteamUserReviewResponseContractReason,
    ) -> SteamUserReviewPairFailure:
        return cls(
            language_code,
            failed_polarity,
            "response_contract",
            SteamUserReviewResponseContractDiagnostic(reason),
        )


@dataclass(frozen=True)
class SteamUserReviewPairResult:
    language_code: SteamReviewLanguage
    status: SteamReviewPairStatus
    strata: tuple[SteamUserReviewStratumProjectionV1, ...]
    failure: SteamUserReviewPairFailure | None = None

    def __post_init__(self) -> None:
        if self.language_code not in _LANGUAGES or self.status not in {
            "collected",
            "source_unavailable",
        }:
            raise ValueError("Steam Reviews pair result is invalid.")
        if self.status == "collected":
            if self.failure is not None or len(self.strata) != 2:
                raise ValueError("Collected Steam Reviews pair is invalid.")
            if tuple(stratum.polarity for stratum in self.strata) != _POLARITIES or any(
                stratum.language_code != self.language_code for stratum in self.strata
            ):
                raise ValueError("Collected Steam Reviews pair strata are invalid.")
            return
        if (
            self.strata
            or self.failure is None
            or self.failure.language_code != self.language_code
        ):
            raise ValueError("Unavailable Steam Reviews pair is invalid.")


@dataclass(frozen=True)
class SteamUserReviewsCollection:
    steam_app_id: int
    language_pairs: tuple[SteamUserReviewPairResult, ...]

    def __post_init__(self) -> None:
        if tuple(pair.language_code for pair in self.language_pairs) != _LANGUAGES:
            raise ValueError("Steam Reviews language-pair order is invalid.")

    @property
    def collected_strata(self) -> tuple[SteamUserReviewStratumProjectionV1, ...]:
        return tuple(stratum for pair in self.language_pairs for stratum in pair.strata)


class SteamUserReviewsService:
    """Collect two independently atomic language pairs in fixed request order."""

    def __init__(
        self,
        transport: SteamUserReviewsTransport,
        *,
        utc_clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        monotonic_clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._transport = transport
        self._utc_clock = utc_clock
        self._monotonic_clock = monotonic_clock

    async def collect(
        self,
        steam_app_id: int,
        *,
        cancel_probe: ReviewCancelProbe | None = None,
    ) -> SteamUserReviewsCollection:
        _validate_request_identity(steam_app_id, "english", "positive")
        deadline = self._monotonic_clock() + STEAM_REVIEWS_STAGE_TIMEOUT_SECONDS
        pairs: list[SteamUserReviewPairResult] = []
        for language in _LANGUAGES:
            await self._check_cancelled(deadline, cancel_probe)
            projected: list[SteamUserReviewStratumProjectionV1] = []
            pair_failure: SteamUserReviewPairFailure | None = None
            for polarity in _POLARITIES:
                await self._check_cancelled(deadline, cancel_probe)
                try:
                    response = await self._transport.fetch_reviews(
                        steam_app_id, language, polarity
                    )
                    await self._check_cancelled(deadline, cancel_probe)
                    projected.append(
                        project_steam_user_review_response(
                            response,
                            steam_app_id=steam_app_id,
                            language=language,
                            polarity=polarity,
                            retrieved_at=self._utc_clock(),
                        )
                    )
                except SteamUserReviewsCancelled:
                    raise
                except SteamUserReviewExpectedFailure as failure:
                    projected.clear()
                    pair_failure = SteamUserReviewPairFailure(
                        language_code=language,
                        failed_polarity=polarity,
                        category=failure.category,
                        response_contract_diagnostic=(
                            failure.response_contract_diagnostic
                        ),
                    )
                    break
                await self._check_cancelled(deadline, cancel_probe)
            if pair_failure is None:
                pairs.append(
                    SteamUserReviewPairResult(
                        language_code=language,
                        status="collected",
                        strata=tuple(projected),
                    )
                )
            else:
                pairs.append(
                    SteamUserReviewPairResult(
                        language_code=language,
                        status="source_unavailable",
                        strata=(),
                        failure=pair_failure,
                    )
                )
        await self._check_cancelled(deadline, cancel_probe)
        return SteamUserReviewsCollection(steam_app_id, tuple(pairs))

    async def _check_cancelled(
        self,
        deadline: float,
        cancel_probe: ReviewCancelProbe | None,
    ) -> None:
        if self._monotonic_clock() >= deadline:
            raise SteamUserReviewsTimeout("The bounded Steam Reviews stage timed out.")
        if cancel_probe is not None and await cancel_probe():
            raise SteamUserReviewsCancelled(
                "The bounded Steam Reviews stage was cancelled safely."
            )


def steam_reviews_endpoint(
    steam_app_id: int, *, protocol: SteamReviewProtocol = "store_v1"
) -> str:
    if type(steam_app_id) is not int or not 1 <= steam_app_id <= UINT32_MAX:
        raise ValueError("steam_app_id is outside uint32")
    if protocol == "web_api_v1":
        # A shared service path alone would lose the evidence's game binding.
        return f"{STEAM_REVIEWS_WEB_API}?appid={steam_app_id}"
    if protocol != "store_v1":
        raise ValueError("Unknown Steam Reviews protocol.")
    return f"https://{STEAM_REVIEWS_HOST}/appreviews/{steam_app_id}"


def steam_reviews_request_url(
    steam_app_id: int,
    language: SteamReviewLanguage,
    polarity: SteamReviewPolarity,
    *,
    protocol: SteamReviewProtocol = "store_v1",
) -> str:
    _validate_request_identity(steam_app_id, language, polarity)
    if protocol == "web_api_v1":
        fields = {
            "appid": steam_app_id,
            "filter": 1,
            "languages": [language],
            "cursor": "*",
            "review_type": 1 if polarity == "positive" else 2,
            "purchase_type": 1,
            "num_per_page": STEAM_REVIEWS_MAX_RECEIVED_ITEMS,
        }
        return (
            STEAM_REVIEWS_WEB_API
            + "?"
            + urlencode({"input_json": json.dumps(fields, separators=(",", ":"))})
        )
    if protocol != "store_v1":
        raise ValueError("Unknown Steam Reviews protocol.")
    query = urlencode(
        (
            ("json", "1"),
            ("filter", "recent"),
            ("language", language),
            ("cursor", "*"),
            ("review_type", polarity),
            ("purchase_type", "all"),
            ("num_per_page", "20"),
        )
    )
    return f"{steam_reviews_endpoint(steam_app_id)}?{query}"


def project_steam_user_review_response(
    response: SteamUserReviewsHttpResponse,
    *,
    steam_app_id: int,
    language: SteamReviewLanguage,
    polarity: SteamReviewPolarity,
    retrieved_at: datetime,
) -> SteamUserReviewStratumProjectionV1:
    _validate_request_identity(steam_app_id, language, polarity)
    _validate_utc(retrieved_at)
    if response.status_code != 200:
        raise SteamUserReviewExpectedFailure("upstream_status")
    _validate_response_headers(
        response.content_type, response.content_encoding, response.content_length
    )
    if type(response.body) is not bytes:
        raise SteamUserReviewExpectedFailure.for_response_contract("response_body_type")
    if len(response.body) > STEAM_REVIEWS_MAX_RESPONSE_BYTES:
        raise SteamUserReviewExpectedFailure.for_response_contract(
            "response_body_limit"
        )
    if response.content_length is not None and int(response.content_length, 10) != len(
        response.body
    ):
        raise SteamUserReviewExpectedFailure.for_response_contract(
            "content_length_mismatch"
        )
    text = _decode_response_utf8(response.body)
    if text is None:
        raise SteamUserReviewExpectedFailure.for_response_contract("utf8_decode")
    payload, json_failure = _load_response_json(text)
    text = ""
    if json_failure is not None:
        raise SteamUserReviewExpectedFailure.for_response_contract(json_failure)
    if not isinstance(payload, dict):
        raise SteamUserReviewExpectedFailure.for_response_contract("top_level_object")
    if response.protocol == "store_v1":
        if type(payload.get("success")) is not int or payload["success"] != 1:
            raise SteamUserReviewExpectedFailure.for_response_contract("success_field")
    elif response.protocol == "web_api_v1":
        # Accept a message or the service envelope, never conflicting siblings.
        if "response" in payload:
            if set(payload) != {"response"} or not isinstance(
                payload["response"], dict
            ):
                raise SteamUserReviewExpectedFailure.for_response_contract(
                    "top_level_object"
                )
            payload = payload["response"]
        if "success" in payload:
            raise SteamUserReviewExpectedFailure.for_response_contract("success_field")
    else:
        raise ValueError("Unknown Steam Reviews protocol.")
    reviews = payload.get("reviews")
    if not isinstance(reviews, list):
        raise SteamUserReviewExpectedFailure.for_response_contract("reviews_array")
    if len(reviews) > STEAM_REVIEWS_MAX_RECEIVED_ITEMS:
        raise SteamUserReviewExpectedFailure.for_response_contract(
            "received_item_limit"
        )
    cursor = payload.get("cursor")
    if cursor is not None and type(cursor) is not str:
        raise SteamUserReviewExpectedFailure.for_response_contract("cursor_shape")
    query_summary = payload.get("query_summary")
    if query_summary is not None:
        if not isinstance(query_summary, dict):
            raise SteamUserReviewExpectedFailure.for_response_contract(
                "query_summary_shape"
            )
        returned = query_summary.get("num_reviews")
        if returned is not None and (
            type(returned) is not int or returned != len(reviews)
        ):
            raise SteamUserReviewExpectedFailure.for_response_contract("returned_count")

    projected, counts = _project_items(reviews, language, polarity)
    projection = SteamUserReviewStratumProjectionV1(
        schema_version=STEAM_REVIEWS_PROJECTION_SCHEMA,
        steam_app_id=steam_app_id,
        language_code=language,
        display_language=_DISPLAY_LANGUAGE[language],
        polarity=polarity,
        endpoint=steam_reviews_endpoint(steam_app_id, protocol=response.protocol),
        request_url=steam_reviews_request_url(
            steam_app_id, language, polarity, protocol=response.protocol
        ),
        retrieved_at=retrieved_at,
        counts=counts,
        items=projected,
    )
    projection.canonical_content_text()
    return projection


def _project_items(
    reviews: list[object],
    language: SteamReviewLanguage,
    polarity: SteamReviewPolarity,
) -> tuple[tuple[SteamUserReviewItemProjection, ...], SteamUserReviewStratumCounts]:
    unique: list[tuple[str, str, datetime, datetime, bool, bool, bool]] = []
    hashes: set[str] = set()
    mismatch = short = overlong = unsafe = duplicate = 0
    expected_vote = polarity == "positive"
    for value in reviews:
        item = _preflight_review_item(value)
        if item.language != language or item.voted_up is not expected_vote:
            mismatch += 1
            continue
        normalized = _normalize_review_text(item.review)
        encoded = normalized.encode("utf-8", "strict")
        if len(normalized) < STEAM_REVIEW_ELIGIBLE_MIN_SCALARS:
            short += 1
            continue
        if (
            len(normalized) > STEAM_REVIEW_ELIGIBLE_MAX_SCALARS
            or len(encoded) > STEAM_REVIEW_ELIGIBLE_MAX_BYTES
        ):
            overlong += 1
            continue
        if not _safe_meaningful(normalized, language):
            unsafe += 1
            continue
        digest = hashlib.sha256(
            _dedupe_text(normalized).encode("utf-8", "strict")
        ).hexdigest()
        if digest in hashes:
            duplicate += 1
            continue
        hashes.add(digest)
        unique.append(
            (
                normalized,
                digest,
                item.timestamp_created,
                item.timestamp_updated,
                item.steam_purchase,
                item.received_for_free,
                item.written_during_early_access,
            )
        )
    selected = unique[:STEAM_REVIEWS_MAX_PROJECTED_ITEMS]
    segment_omitted = len(unique) - len(selected)
    items = tuple(
        SteamUserReviewItemProjection(
            locator=f"reviews[{language}:{polarity}:{index:02d}]",
            text=item[0],
            normalized_text_sha256=item[1],
            timestamp_created=item[2],
            timestamp_updated=item[3],
            steam_purchase=item[4],
            received_for_free=item[5],
            written_during_early_access=item[6],
        )
        for index, item in enumerate(selected, 1)
    )
    created_values = tuple(item.timestamp_created for item in items)
    counts = SteamUserReviewStratumCounts(
        received_count=len(reviews),
        language_or_polarity_mismatch_omitted_count=mismatch,
        eligible_count=len(unique),
        projected_count=len(items),
        duplicate_omitted_count=duplicate,
        unsafe_omitted_count=unsafe,
        short_omitted_count=short,
        overlong_omitted_count=overlong,
        segment_bound_omitted_count=segment_omitted,
        steam_purchase_projected_count=sum(item.steam_purchase for item in items),
        received_for_free_projected_count=sum(item.received_for_free for item in items),
        early_access_projected_count=sum(
            item.written_during_early_access for item in items
        ),
        oldest_projected_at=min(created_values) if created_values else None,
        newest_projected_at=max(created_values) if created_values else None,
    )
    return items, counts


def _preflight_review_item(value: object) -> _ValidatedSteamUserReviewItem:
    if not isinstance(value, dict):
        raise SteamUserReviewExpectedFailure.for_response_contract("review_item_object")
    required = (
        "language",
        "review",
        "timestamp_created",
        "timestamp_updated",
        "voted_up",
        "steam_purchase",
        "received_for_free",
        "written_during_early_access",
    )
    if any(key not in value for key in required):
        raise SteamUserReviewExpectedFailure.for_response_contract("required_fields")
    item_language = value["language"]
    review = value["review"]
    created = value["timestamp_created"]
    updated = value["timestamp_updated"]
    voted_up = value["voted_up"]
    auxiliary_flags = (
        value["steam_purchase"],
        value["received_for_free"],
        value["written_during_early_access"],
    )
    if type(item_language) is not str:
        raise SteamUserReviewExpectedFailure.for_response_contract(
            "language_type_or_value"
        )
    if type(review) is not str:
        raise SteamUserReviewExpectedFailure.for_response_contract("review_text_type")
    review_bytes = _encode_review_utf8(review)
    if review_bytes is None:
        raise SteamUserReviewExpectedFailure.for_response_contract("review_text_utf8")
    if type(created) is not int or created <= 0:
        raise SteamUserReviewExpectedFailure.for_response_contract("created_timestamp")
    if type(updated) is not int or updated < created:
        raise SteamUserReviewExpectedFailure.for_response_contract("updated_timestamp")
    if any(type(flag) is not bool for flag in auxiliary_flags):
        raise SteamUserReviewExpectedFailure.for_response_contract(
            "auxiliary_flag_types"
        )
    if type(voted_up) is not bool:
        raise SteamUserReviewExpectedFailure.for_response_contract(
            "polarity_type_or_value"
        )
    if len(review) > STEAM_REVIEW_RECEIVE_SCALARS:
        raise SteamUserReviewExpectedFailure.for_response_contract(
            "review_text_scalar_limit"
        )
    if len(review_bytes) > STEAM_REVIEW_RECEIVE_BYTES:
        raise SteamUserReviewExpectedFailure.for_response_contract(
            "review_text_byte_limit"
        )
    timestamps = _convert_provider_timestamps(created, updated)
    if timestamps is None:
        raise SteamUserReviewExpectedFailure.for_response_contract(
            "timestamp_conversion"
        )
    return _ValidatedSteamUserReviewItem(
        language=item_language,
        review=review,
        timestamp_created=timestamps[0],
        timestamp_updated=timestamps[1],
        voted_up=voted_up,
        steam_purchase=auxiliary_flags[0],
        received_for_free=auxiliary_flags[1],
        written_during_early_access=auxiliary_flags[2],
    )


def _normalize_review_text(value: str) -> str:
    return (
        unicodedata.normalize("NFC", value)
        .replace("\r\n", "\n")
        .replace("\r", "\n")
        .strip()
    )


def _dedupe_text(value: str) -> str:
    return _UNICODE_WHITESPACE.sub(" ", _normalize_review_text(value)).casefold()


def _is_moderation_placeholder(value: str) -> bool:
    notice = _dedupe_text(value)
    if notice.startswith("[i]") and notice.endswith("[/i]"):
        notice = notice[3:-4].strip()
    return notice == _MODERATION_PLACEHOLDER


def _safe_meaningful(value: str, language: SteamReviewLanguage) -> bool:
    if any(unicodedata.category(character) in {"Cc", "Cs"} for character in value):
        return False
    if _is_moderation_placeholder(value):
        return False
    without_urls = _URL.sub("", value)
    alphanumeric = [character for character in without_urls if character.isalnum()]
    if (
        not alphanumeric
        or len(set(character.casefold() for character in alphanumeric)) <= 1
    ):
        return False
    if language == "english":
        return _english_meaningful(value)
    han_count = sum(
        unicodedata.name(character, "").startswith(
            ("CJK UNIFIED IDEOGRAPH-", "CJK COMPATIBILITY IDEOGRAPH-")
        )
        for character in value
    )
    return (
        han_count >= 6 and sum(character.isalnum() for character in value) >= 8
    ) or _english_meaningful(value)


def _english_meaningful(value: str) -> bool:
    return (
        sum(any(character.isalnum() for character in token) for token in value.split())
        >= 3
    )


def _counts_dict(counts: SteamUserReviewStratumCounts) -> dict[str, object]:
    return {
        "duplicate_omitted_count": counts.duplicate_omitted_count,
        "early_access_projected_count": counts.early_access_projected_count,
        "eligible_count": counts.eligible_count,
        "newest_projected_at": _utc_text(counts.newest_projected_at),
        "oldest_projected_at": _utc_text(counts.oldest_projected_at),
        "overlong_omitted_count": counts.overlong_omitted_count,
        "projected_count": counts.projected_count,
        "received_count": counts.received_count,
        "received_for_free_projected_count": counts.received_for_free_projected_count,
        "segment_bound_omitted_count": counts.segment_bound_omitted_count,
        "short_omitted_count": counts.short_omitted_count,
        "steam_purchase_projected_count": counts.steam_purchase_projected_count,
        "unsafe_omitted_count": counts.unsafe_omitted_count,
    }


def _validate_request_identity(
    steam_app_id: int,
    language: SteamReviewLanguage,
    polarity: SteamReviewPolarity,
) -> None:
    if (
        type(steam_app_id) is not int
        or not 1 <= steam_app_id <= UINT32_MAX
        or language not in _LANGUAGES
        or polarity not in _POLARITIES
    ):
        raise ValueError("Steam Reviews request identity is invalid.")


class _DuplicateJsonKeyError(Exception):
    """Typed private JSON rejection sentinel."""


class _NonFiniteJsonNumberError(Exception):
    """Typed private JSON rejection sentinel."""


def _decode_response_utf8(value: bytes) -> str | None:
    try:
        return value.decode("utf-8", "strict")
    except UnicodeDecodeError:
        return None


def _load_response_json(
    value: str,
) -> tuple[object, SteamUserReviewResponseContractReason | None]:
    try:
        return (
            json.loads(
                value,
                object_pairs_hook=_unique_object,
                parse_constant=_reject_constant,
            ),
            None,
        )
    except json.JSONDecodeError:
        return None, "json_syntax"
    except _DuplicateJsonKeyError:
        return None, "duplicate_json_key"
    except _NonFiniteJsonNumberError:
        return None, "non_finite_json_number"


def _encode_review_utf8(value: str) -> bytes | None:
    try:
        return value.encode("utf-8", "strict")
    except UnicodeEncodeError:
        return None


def _convert_provider_timestamps(
    created: int, updated: int
) -> tuple[datetime, datetime] | None:
    try:
        return datetime.fromtimestamp(created, UTC), datetime.fromtimestamp(
            updated, UTC
        )
    except (OSError, OverflowError, ValueError):
        return None


def _validate_response_headers(
    content_type: str | None,
    content_encoding: str | None,
    content_length: str | None,
) -> None:
    if content_encoding is not None and (
        type(content_encoding) is not str
        or content_encoding.strip().lower() != "identity"
    ):
        raise SteamUserReviewExpectedFailure.for_response_contract("content_encoding")
    if type(content_type) is not str:
        raise SteamUserReviewExpectedFailure.for_response_contract("content_type_media")
    parts = [part.strip() for part in content_type.split(";")]
    if parts[0].lower() != "application/json":
        raise SteamUserReviewExpectedFailure.for_response_contract("content_type_media")
    if len(parts) > 2:
        raise SteamUserReviewExpectedFailure.for_response_contract(
            "content_type_parameters"
        )
    if len(parts) == 2:
        name, separator, charset = parts[1].partition("=")
        if (
            separator != "="
            or name.strip().lower() != "charset"
            or charset.strip().strip('"').lower() != "utf-8"
        ):
            raise SteamUserReviewExpectedFailure.for_response_contract(
                "content_type_parameters"
            )
    if content_length is not None:
        if (
            type(content_length) is not str
            or not content_length.isascii()
            or not content_length.isdecimal()
        ):
            raise SteamUserReviewExpectedFailure.for_response_contract(
                "content_length_syntax"
            )
        if int(content_length, 10) > STEAM_REVIEWS_MAX_RESPONSE_BYTES:
            raise SteamUserReviewExpectedFailure.for_response_contract(
                "content_length_declared_limit"
            )


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    value: dict[str, object] = {}
    for key, item in pairs:
        if key in value:
            raise _DuplicateJsonKeyError
        value[key] = item
    return value


def _reject_constant(_value: str) -> None:
    raise _NonFiniteJsonNumberError


def _validate_utc(value: datetime) -> None:
    if value.tzinfo is None or value.utcoffset() != UTC.utcoffset(value):
        raise ValueError("timestamp must be aware UTC")


def _utc_text(value: datetime | None) -> str | None:
    return value.isoformat().replace("+00:00", "Z") if value is not None else None
