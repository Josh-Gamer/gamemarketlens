"""Process-memory authority for one Steam browser-page handoff."""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, field_validator

from game_market_intel.identity.models import normalize_bounded_text
from game_market_intel.sources.steam_store_html import (
    TITLE_BYTES,
    TITLE_SCALARS,
    UINT32_MAX,
)

HANDOFF_PROTOCOL: Literal["gmi_steam_page_handoff_v1"] = "gmi_steam_page_handoff_v1"
CAPTURE_PROTOCOL: Literal["steam_store_browser_parser_capsule_v1"] = (
    "steam_store_browser_parser_capsule_v1"
)
CAPTURE_METHOD: Literal["webextension_active_tab"] = "webextension_active_tab"
ELIGIBILITY_TTL_SECONDS = 5 * 60
PAIRING_TTL_SECONDS = 10 * 60
PAIRING_ID_PATTERN = r"^[A-Za-z0-9_-]{22}$"
PAIRING_TOKEN_PATTERN = r"^[A-Za-z0-9_-]{43}$"
BRIDGE_NONCE_PATTERN = r"^[A-Za-z0-9_-]{22}$"
MAX_PAGE_URL_SCALARS = 2_048
MAX_PAGE_URL_BYTES = 8_192
MAX_PAGE_HTML_SCALARS = 32_768
MAX_PAGE_HTML_BYTES = 131_072
MAX_REPLAY_TOMBSTONES = 128


class _CompositeFields(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    igdb_id: int = Field(gt=0)
    selected_title: str
    steam_app_id: int = Field(gt=0, le=UINT32_MAX)
    steam_expected_title: str
    research_object_revision: int = Field(gt=0)

    @field_validator("selected_title", "steam_expected_title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        return normalize_bounded_text(
            value,
            minimum_scalars=1,
            maximum_scalars=TITLE_SCALARS,
            maximum_bytes=TITLE_BYTES,
        )


class SteamBrowserHandoffBeginRequest(_CompositeFields):
    handoff_stage: Literal["begin"]


class SteamBrowserHandoffSubmitRequest(_CompositeFields):
    handoff_stage: Literal["submit"]
    pairing_id: str = Field(pattern=PAIRING_ID_PATTERN)
    pairing_token: str = Field(pattern=PAIRING_TOKEN_PATTERN, repr=False)
    bridge_nonce: str = Field(pattern=BRIDGE_NONCE_PATTERN)
    capture_method: Literal["webextension_active_tab"]
    capture_protocol: Literal["steam_store_browser_parser_capsule_v1"]
    page_url: str
    page_html: str = Field(repr=False)

    @field_validator("page_url")
    @classmethod
    def validate_page_url_bound(cls, value: str) -> str:
        if (
            not value
            or len(value) > MAX_PAGE_URL_SCALARS
            or len(value.encode("utf-8", "strict")) > MAX_PAGE_URL_BYTES
        ):
            raise ValueError("page_url is outside its bound")
        return value

    @field_validator("page_html")
    @classmethod
    def validate_page_html_bound(cls, value: str) -> str:
        if (
            len(value) > MAX_PAGE_HTML_SCALARS
            or len(value.encode("utf-8", "strict")) > MAX_PAGE_HTML_BYTES
        ):
            raise ValueError("page_html is outside its bound")
        return value


class SteamBrowserHandoffCancelRequest(_CompositeFields):
    handoff_stage: Literal["cancel"]
    pairing_id: str = Field(pattern=PAIRING_ID_PATTERN)
    pairing_token: str = Field(pattern=PAIRING_TOKEN_PATTERN, repr=False)
    bridge_nonce: str = Field(pattern=BRIDGE_NONCE_PATTERN)
    cancel_reason: Literal["user_cancelled", "source_age_assurance_unsupported"]


SteamBrowserHandoffRequest = Annotated[
    SteamBrowserHandoffBeginRequest
    | SteamBrowserHandoffSubmitRequest
    | SteamBrowserHandoffCancelRequest,
    Field(discriminator="handoff_stage"),
]
STEAM_BROWSER_HANDOFF_REQUEST_ADAPTER: TypeAdapter[SteamBrowserHandoffRequest] = (
    TypeAdapter(SteamBrowserHandoffRequest)
)


@dataclass(frozen=True)
class SteamBrowserResearchComposite:
    igdb_id: int
    selected_title: str
    steam_app_id: int
    steam_expected_title: str
    research_object_revision: int

    @classmethod
    def from_request(cls, request: _CompositeFields) -> SteamBrowserResearchComposite:
        return cls(
            igdb_id=request.igdb_id,
            selected_title=request.selected_title,
            steam_app_id=request.steam_app_id,
            steam_expected_title=request.steam_expected_title,
            research_object_revision=request.research_object_revision,
        )

    def ordered_dict(self) -> dict[str, int | str]:
        return {
            "igdb_id": self.igdb_id,
            "selected_title": self.selected_title,
            "steam_app_id": self.steam_app_id,
            "steam_expected_title": self.steam_expected_title,
            "research_object_revision": self.research_object_revision,
        }


@dataclass(frozen=True)
class SteamBrowserSubmission:
    composite: SteamBrowserResearchComposite
    pairing_id: str
    pairing_token: str = field(repr=False)
    bridge_nonce: str
    capture_protocol: Literal["steam_store_browser_parser_capsule_v1"]
    page_url: str

    @classmethod
    def from_request(
        cls, request: SteamBrowserHandoffSubmitRequest
    ) -> SteamBrowserSubmission:
        return cls(
            composite=SteamBrowserResearchComposite.from_request(request),
            pairing_id=request.pairing_id,
            pairing_token=request.pairing_token,
            bridge_nonce=request.bridge_nonce,
            capture_protocol=request.capture_protocol,
            page_url=request.page_url,
        )


SteamBrowserHandoffErrorCategory = Literal[
    "source_browser_handoff_not_eligible",
    "source_browser_handoff_expired",
    "source_browser_handoff_replayed",
    "source_browser_handoff_stale",
    "source_identity_mismatch",
    "research_report_busy",
]


@dataclass(frozen=True)
class SteamBrowserHandoffError(Exception):
    category: SteamBrowserHandoffErrorCategory
    message: str
    status_code: int = 409
    field: str | None = None


@dataclass(frozen=True)
class SteamBrowserPairingIssue:
    pairing_id: str
    pairing_token: str = field(repr=False)
    bridge_nonce: str
    expires_at: datetime
    composite: SteamBrowserResearchComposite


def _mismatched_composite_field(
    expected: SteamBrowserResearchComposite,
    submitted: SteamBrowserResearchComposite,
) -> str | None:
    if expected.igdb_id != submitted.igdb_id:
        return "igdb_id"
    if expected.selected_title != submitted.selected_title:
        return "selected_title"
    if expected.steam_app_id != submitted.steam_app_id:
        return "steam_app_id"
    if expected.steam_expected_title != submitted.steam_expected_title:
        return "steam_expected_title"
    return None


@dataclass(frozen=True)
class _EligibilityGrant:
    composite: SteamBrowserResearchComposite
    expires_monotonic: float


@dataclass(frozen=True)
class _PairingRecord:
    pairing_id: str
    token_digest: bytes = field(repr=False)
    bridge_nonce: str
    composite: SteamBrowserResearchComposite
    handoff_protocol: Literal["gmi_steam_page_handoff_v1"]
    capture_protocol: Literal["steam_store_browser_parser_capsule_v1"]
    issued_monotonic: float
    expires_monotonic: float
    expires_at: datetime
    claimed: bool = False


@dataclass(frozen=True)
class _ReplayTombstone:
    pairing_id: str
    token_digest: bytes = field(repr=False)
    bridge_nonce: str
    composite: SteamBrowserResearchComposite
    handoff_protocol: Literal["gmi_steam_page_handoff_v1"]
    capture_protocol: Literal["steam_store_browser_parser_capsule_v1"]
    expires_monotonic: float
    state: Literal["consumed", "cancelled"]


class SteamBrowserHandoffCoordinator:
    """Thread-safe, app-instance-owned eligibility and single-use pairing state."""

    def __init__(
        self,
        *,
        monotonic_clock: Callable[[], float] = time.monotonic,
        utc_clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        token_bytes: Callable[[int], bytes] = secrets.token_bytes,
    ) -> None:
        self._monotonic_clock = monotonic_clock
        self._utc_clock = utc_clock
        self._token_bytes = token_bytes
        self._lock = threading.Lock()
        self._grant: _EligibilityGrant | None = None
        self._pairing: _PairingRecord | None = None
        self._tombstones: dict[str, _ReplayTombstone] = {}

    def register_eligibility(self, composite: SteamBrowserResearchComposite) -> None:
        now = self._monotonic_clock()
        with self._lock:
            self._cleanup_tombstones(now)
            self._grant = _EligibilityGrant(
                composite=composite,
                expires_monotonic=now + ELIGIBILITY_TTL_SECONDS,
            )
            self._pairing = None

    def begin(
        self,
        composite: SteamBrowserResearchComposite,
    ) -> SteamBrowserPairingIssue:
        now = self._monotonic_clock()
        with self._lock:
            self._cleanup_tombstones(now)
            grant = self._grant
            if grant is None:
                raise self._not_eligible()
            if now >= grant.expires_monotonic:
                self._grant = None
                raise SteamBrowserHandoffError(
                    "source_browser_handoff_expired",
                    "The Steam browser-handoff eligibility grant expired.",
                )
            if not hmac.compare_digest(
                self._composite_digest(composite),
                self._composite_digest(grant.composite),
            ):
                raise SteamBrowserHandoffError(
                    "source_browser_handoff_stale",
                    "The Steam browser-handoff research object is stale.",
                )
            if len(self._tombstones) >= MAX_REPLAY_TOMBSTONES:
                raise SteamBrowserHandoffError(
                    "research_report_busy",
                    "The bounded Steam browser-handoff replay ledger is full.",
                )
            self._grant = None
            self._pairing = None
            pairing_id = self._new_unique_token(16)
            pairing_token = self._canonical_token(32)
            bridge_nonce = self._canonical_token(16)
            utc_now = self._utc_clock()
            if (
                utc_now.tzinfo is None
                or utc_now.utcoffset() is None
                or utc_now.utcoffset() != UTC.utcoffset(utc_now)
            ):
                raise RuntimeError("Steam browser handoff UTC clock is invalid")
            expires_at = utc_now + timedelta(seconds=PAIRING_TTL_SECONDS)
            self._pairing = _PairingRecord(
                pairing_id=pairing_id,
                token_digest=self._token_digest(pairing_token),
                bridge_nonce=bridge_nonce,
                composite=composite,
                handoff_protocol=HANDOFF_PROTOCOL,
                capture_protocol=CAPTURE_PROTOCOL,
                issued_monotonic=now,
                expires_monotonic=now + PAIRING_TTL_SECONDS,
                expires_at=expires_at,
            )
            return SteamBrowserPairingIssue(
                pairing_id=pairing_id,
                pairing_token=pairing_token,
                bridge_nonce=bridge_nonce,
                expires_at=expires_at,
                composite=composite,
            )

    def validate_submission(self, submission: SteamBrowserSubmission) -> None:
        now = self._monotonic_clock()
        with self._lock:
            self._validate_locked(submission, now)

    def claim_submission(self, submission: SteamBrowserSubmission) -> None:
        """Freeze validated pairing admission for one server-owned execution."""
        now = self._monotonic_clock()
        with self._lock:
            pairing = self._validate_locked(submission, now)
            if pairing.claimed:
                raise self._not_eligible()
            self._pairing = replace(pairing, claimed=True)

    def consume_submission(self, submission: SteamBrowserSubmission) -> None:
        now = self._monotonic_clock()
        with self._lock:
            pairing = self._validate_locked(submission, now)
            self._pairing = None
            self._tombstones[pairing.pairing_id] = _ReplayTombstone(
                pairing_id=pairing.pairing_id,
                token_digest=pairing.token_digest,
                bridge_nonce=pairing.bridge_nonce,
                composite=pairing.composite,
                handoff_protocol=pairing.handoff_protocol,
                capture_protocol=pairing.capture_protocol,
                expires_monotonic=pairing.expires_monotonic,
                state="consumed",
            )

    def cancel(
        self,
        request: SteamBrowserHandoffCancelRequest,
    ) -> None:
        submission = SteamBrowserSubmission(
            composite=SteamBrowserResearchComposite.from_request(request),
            pairing_id=request.pairing_id,
            pairing_token=request.pairing_token,
            bridge_nonce=request.bridge_nonce,
            capture_protocol=CAPTURE_PROTOCOL,
            page_url="",
        )
        now = self._monotonic_clock()
        with self._lock:
            pairing = self._validate_locked(submission, now)
            self._pairing = None
            self._tombstones[pairing.pairing_id] = _ReplayTombstone(
                pairing_id=pairing.pairing_id,
                token_digest=pairing.token_digest,
                bridge_nonce=pairing.bridge_nonce,
                composite=pairing.composite,
                handoff_protocol=pairing.handoff_protocol,
                capture_protocol=pairing.capture_protocol,
                expires_monotonic=pairing.expires_monotonic,
                state="cancelled",
            )

    def _validate_locked(
        self,
        submission: SteamBrowserSubmission,
        now: float,
    ) -> _PairingRecord:
        self._cleanup_tombstones(now)
        presented_digest = self._token_digest(submission.pairing_token)
        pairing = self._pairing
        if pairing is not None and pairing.pairing_id == submission.pairing_id:
            if not pairing.claimed and now >= pairing.expires_monotonic:
                self._pairing = None
                raise SteamBrowserHandoffError(
                    "source_browser_handoff_expired",
                    "The Steam browser-handoff pairing expired.",
                )
            if not hmac.compare_digest(pairing.token_digest, presented_digest):
                raise self._not_eligible()
            composite_field = _mismatched_composite_field(
                pairing.composite, submission.composite
            )
            if composite_field is not None:
                raise SteamBrowserHandoffError(
                    "source_identity_mismatch",
                    "The Steam browser-handoff binding no longer matches the "
                    "confirmed selection.",
                    field=composite_field,
                )
            if (
                pairing.bridge_nonce != submission.bridge_nonce
                or pairing.composite.research_object_revision
                != submission.composite.research_object_revision
                or pairing.capture_protocol != submission.capture_protocol
                or pairing.handoff_protocol != HANDOFF_PROTOCOL
            ):
                raise SteamBrowserHandoffError(
                    "source_browser_handoff_stale",
                    "The Steam browser-handoff pairing is stale.",
                )
            return pairing
        tombstone = self._tombstones.get(submission.pairing_id)
        if tombstone is not None:
            if not hmac.compare_digest(tombstone.token_digest, presented_digest):
                raise self._not_eligible()
            composite_field = _mismatched_composite_field(
                tombstone.composite, submission.composite
            )
            if composite_field is not None:
                raise SteamBrowserHandoffError(
                    "source_identity_mismatch",
                    "The Steam browser-handoff binding no longer matches the "
                    "confirmed selection.",
                    field=composite_field,
                )
            if (
                tombstone.bridge_nonce != submission.bridge_nonce
                or tombstone.composite.research_object_revision
                != submission.composite.research_object_revision
                or tombstone.capture_protocol != submission.capture_protocol
                or tombstone.handoff_protocol != HANDOFF_PROTOCOL
            ):
                raise SteamBrowserHandoffError(
                    "source_browser_handoff_stale",
                    "The Steam browser-handoff pairing is stale.",
                )
            raise SteamBrowserHandoffError(
                "source_browser_handoff_replayed",
                "The Steam browser-handoff pairing was already used or cancelled.",
            )
        raise self._not_eligible()

    def _cleanup_tombstones(self, now: float) -> None:
        expired = [
            pairing_id
            for pairing_id, tombstone in self._tombstones.items()
            if now >= tombstone.expires_monotonic
        ]
        for pairing_id in expired:
            del self._tombstones[pairing_id]

    def _new_unique_token(self, size: int) -> str:
        for _attempt in range(8):
            candidate = self._canonical_token(size)
            if (
                self._pairing is None or self._pairing.pairing_id != candidate
            ) and candidate not in self._tombstones:
                return candidate
        raise RuntimeError("Steam browser handoff token generator collided")

    def _canonical_token(self, size: int) -> str:
        raw = self._token_bytes(size)
        if type(raw) is not bytes or len(raw) != size:
            raise RuntimeError("Steam browser handoff token generator is invalid")
        return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")

    @staticmethod
    def _token_digest(token: str) -> bytes:
        return hashlib.sha256(token.encode("ascii", "strict")).digest()

    @staticmethod
    def _composite_digest(composite: SteamBrowserResearchComposite) -> bytes:
        payload = "\x1f".join(
            (
                str(composite.igdb_id),
                composite.selected_title,
                str(composite.steam_app_id),
                composite.steam_expected_title,
                str(composite.research_object_revision),
            )
        ).encode("utf-8", "strict")
        return hashlib.sha256(payload).digest()

    @staticmethod
    def _not_eligible() -> SteamBrowserHandoffError:
        return SteamBrowserHandoffError(
            "source_browser_handoff_not_eligible",
            "No matching Steam browser-handoff grant or pairing is active.",
        )
