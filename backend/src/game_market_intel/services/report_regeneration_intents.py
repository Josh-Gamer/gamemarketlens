"""Process-memory authority for single-use same-scope regeneration."""

from __future__ import annotations

import base64
import re
import secrets
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Literal, NoReturn

from game_market_intel.research_reports.published_results import (
    AutomaticReportFamily,
    EligibleAutomaticReportOperation,
)
from game_market_intel.research_reports.regeneration_descriptors import (
    AutomaticReportRegenerationDescriptor,
)
from game_market_intel.services.steam_browser_handoff import (
    PAIRING_TTL_SECONDS,
    SteamBrowserResearchComposite,
)

REGENERATION_INTENT_TTL_SECONDS = 10 * 60
MAX_ACTIVE_REGENERATION_INTENTS = 32
MAX_REGENERATION_INTENT_TOMBSTONES = 128
REGENERATION_INTENT_ID_PATTERN = r"^[A-Za-z0-9_-]{43}$"
_INTENT_ID = re.compile(REGENERATION_INTENT_ID_PATTERN)

type RegenerationExecutionKind = Literal["direct", "browser_assisted"]
type RegenerationBrowserCapability = Literal["steam_store_profile", "player_feedback"]
type RegenerationIntentState = Literal["active", "consumed", "expired", "cancelled"]
type RegenerationIntentErrorCategory = Literal[
    "research_report_regeneration_unavailable",
    "research_report_regeneration_intent_expired",
    "research_report_regeneration_intent_replayed",
    "research_report_regeneration_intent_stale",
]

_DIRECT_OPERATIONS = frozenset(
    {
        "research_report_igdb_game_profile_run",
        "research_report_igdb_itad_price_snapshot_run",
        "research_report_igdb_opencritic_critic_evidence_run",
        "research_report_joint_game_evidence_run",
        "research_report_wikidata_game_profile_run",
        "research_report_igdb_wikidata_game_profile_run",
        "research_report_igdb_steam_store_profile_run",
        "research_report_igdb_steam_store_player_feedback_run",
    }
)
_BROWSER_CAPABILITIES: dict[str, RegenerationBrowserCapability] = {
    "research_report_igdb_steam_store_browser_page_run": "steam_store_profile",
    "research_report_igdb_steam_store_player_feedback_browser_page_run": (
        "player_feedback"
    ),
}


@dataclass(frozen=True)
class ReportRegenerationIntentError(Exception):
    category: RegenerationIntentErrorCategory
    message: str
    status_code: int = 409


@dataclass(frozen=True)
class RegenerationIntentBinding:
    parent_report_id: str
    research_object_id: str
    research_object_title: str
    generation_operation: EligibleAutomaticReportOperation
    report_family: AutomaticReportFamily
    regeneration_descriptor: AutomaticReportRegenerationDescriptor
    scope_sha256: str
    execution_kind: RegenerationExecutionKind
    browser_capability: RegenerationBrowserCapability | None


@dataclass(frozen=True)
class RegenerationIntentIssue:
    regeneration_intent_id: str = field(repr=False)
    binding: RegenerationIntentBinding
    issued_at: datetime
    expires_at: datetime


@dataclass(frozen=True)
class _IntentRecord:
    regeneration_intent_id: str = field(repr=False)
    binding: RegenerationIntentBinding
    issued_monotonic: float
    expires_monotonic: float
    issued_at: datetime
    expires_at: datetime


@dataclass(frozen=True)
class _IntentTombstone:
    regeneration_intent_id: str = field(repr=False)
    state: Literal["consumed", "expired", "cancelled"]
    expires_monotonic: float


@dataclass(frozen=True)
class RegenerationBrowserPairingContext:
    pairing_id: str
    binding: RegenerationIntentBinding
    composite: SteamBrowserResearchComposite
    browser_capability: RegenerationBrowserCapability
    expires_monotonic: float


class RegenerationIntentCoordinator:
    """Thread-safe, app-instance-owned, zero-I/O intent authority."""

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
        self._active: dict[str, _IntentRecord] = {}
        self._active_by_parent: dict[str, str] = {}
        self._tombstones: dict[str, _IntentTombstone] = {}

    def create(self, binding: RegenerationIntentBinding) -> RegenerationIntentIssue:
        now = self._monotonic_clock()
        utc_now = self._validated_utc_now()
        with self._lock:
            self._cleanup(now)
            if binding.parent_report_id in self._active_by_parent:
                raise self._unavailable(
                    "A same-scope regeneration intent is already active for this "
                    "report."
                )
            if len(self._active) >= MAX_ACTIVE_REGENERATION_INTENTS:
                raise self._unavailable(
                    "The bounded same-scope regeneration intent capacity is full."
                )
            if (
                len(self._active) + len(self._tombstones)
                >= MAX_REGENERATION_INTENT_TOMBSTONES
            ):
                raise self._unavailable(
                    "The bounded same-scope regeneration replay ledger is full."
                )
            intent_id = self._new_unique_id()
            expires_at = utc_now + timedelta(seconds=REGENERATION_INTENT_TTL_SECONDS)
            record = _IntentRecord(
                regeneration_intent_id=intent_id,
                binding=binding,
                issued_monotonic=now,
                expires_monotonic=now + REGENERATION_INTENT_TTL_SECONDS,
                issued_at=utc_now,
                expires_at=expires_at,
            )
            self._active[intent_id] = record
            self._active_by_parent[binding.parent_report_id] = intent_id
            return RegenerationIntentIssue(
                regeneration_intent_id=intent_id,
                binding=binding,
                issued_at=utc_now,
                expires_at=expires_at,
            )

    def consume(
        self,
        intent_id: str,
        *,
        execution_kind: RegenerationExecutionKind,
        browser_capability: RegenerationBrowserCapability | None = None,
    ) -> RegenerationIntentBinding:
        self._validate_presented_id(intent_id)
        now = self._monotonic_clock()
        with self._lock:
            self._cleanup(now)
            record = self._active.get(intent_id)
            if record is None:
                self._raise_from_tombstone_or_unknown(intent_id)
            if (
                record.binding.execution_kind != execution_kind
                or record.binding.browser_capability != browser_capability
            ):
                raise self._stale()
            del self._active[intent_id]
            self._active_by_parent.pop(record.binding.parent_report_id, None)
            self._tombstones[intent_id] = _IntentTombstone(
                regeneration_intent_id=intent_id,
                state="consumed",
                expires_monotonic=(
                    record.expires_monotonic + REGENERATION_INTENT_TTL_SECONDS
                ),
            )
            return record.binding

    def cancel(self, intent_id: str) -> None:
        self._validate_presented_id(intent_id)
        now = self._monotonic_clock()
        with self._lock:
            self._cleanup(now)
            record = self._active.pop(intent_id, None)
            if record is None:
                self._raise_from_tombstone_or_unknown(intent_id)
            self._active_by_parent.pop(record.binding.parent_report_id, None)
            self._tombstones[intent_id] = _IntentTombstone(
                regeneration_intent_id=intent_id,
                state="cancelled",
                expires_monotonic=(
                    record.expires_monotonic + REGENERATION_INTENT_TTL_SECONDS
                ),
            )

    def _cleanup(self, now: float) -> None:
        expired_ids = [
            intent_id
            for intent_id, record in self._active.items()
            if now >= record.expires_monotonic
        ]
        for intent_id in expired_ids:
            record = self._active.pop(intent_id)
            self._active_by_parent.pop(record.binding.parent_report_id, None)
            self._tombstones[intent_id] = _IntentTombstone(
                regeneration_intent_id=intent_id,
                state="expired",
                expires_monotonic=(now + REGENERATION_INTENT_TTL_SECONDS),
            )
        expired_tombstones = [
            intent_id
            for intent_id, tombstone in self._tombstones.items()
            if now >= tombstone.expires_monotonic
        ]
        for intent_id in expired_tombstones:
            del self._tombstones[intent_id]

    def _new_unique_id(self) -> str:
        for _attempt in range(8):
            raw = self._token_bytes(32)
            if type(raw) is not bytes or len(raw) != 32:
                raise RuntimeError("Regeneration intent token generator is invalid")
            candidate = base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")
            if candidate not in self._active and candidate not in self._tombstones:
                return candidate
        raise RuntimeError("Regeneration intent token generator collided")

    def _validated_utc_now(self) -> datetime:
        value = self._utc_clock()
        if (
            value.tzinfo is None
            or value.utcoffset() is None
            or value.utcoffset() != UTC.utcoffset(value)
        ):
            raise RuntimeError("Regeneration intent UTC clock is invalid")
        return value

    @staticmethod
    def _validate_presented_id(intent_id: str) -> None:
        if _INTENT_ID.fullmatch(intent_id) is None:
            raise RegenerationIntentCoordinator._stale()

    def _raise_from_tombstone_or_unknown(self, intent_id: str) -> NoReturn:
        tombstone = self._tombstones.get(intent_id)
        if tombstone is None:
            raise self._stale()
        if tombstone.state == "expired":
            raise ReportRegenerationIntentError(
                "research_report_regeneration_intent_expired",
                "The same-scope regeneration intent expired.",
            )
        raise ReportRegenerationIntentError(
            "research_report_regeneration_intent_replayed",
            "The same-scope regeneration intent was already used or cancelled.",
        )

    @staticmethod
    def _unavailable(message: str) -> ReportRegenerationIntentError:
        return ReportRegenerationIntentError(
            "research_report_regeneration_unavailable", message
        )

    @staticmethod
    def _stale() -> ReportRegenerationIntentError:
        return ReportRegenerationIntentError(
            "research_report_regeneration_intent_stale",
            "The same-scope regeneration intent is unavailable or stale.",
        )


class RegenerationBrowserContextCoordinator:
    """Private pairing-to-lineage context isolated from public handoff payloads."""

    def __init__(
        self,
        *,
        monotonic_clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._monotonic_clock = monotonic_clock
        self._lock = threading.Lock()
        self._contexts: dict[str, RegenerationBrowserPairingContext] = {}

    def bind(
        self,
        pairing_id: str,
        binding: RegenerationIntentBinding,
        composite: SteamBrowserResearchComposite,
        browser_capability: RegenerationBrowserCapability,
    ) -> None:
        now = self._monotonic_clock()
        with self._lock:
            self._cleanup(now)
            if pairing_id in self._contexts:
                raise ReportRegenerationIntentError(
                    "research_report_regeneration_unavailable",
                    "The browser-assisted regeneration pairing is already bound.",
                )
            stale_pairing_ids = [
                existing_id
                for existing_id, context in self._contexts.items()
                if context.browser_capability == browser_capability
            ]
            for stale_pairing_id in stale_pairing_ids:
                del self._contexts[stale_pairing_id]
            if len(self._contexts) >= 2:
                raise ReportRegenerationIntentError(
                    "research_report_regeneration_unavailable",
                    "The bounded browser-assisted regeneration capacity is full.",
                )
            self._contexts[pairing_id] = RegenerationBrowserPairingContext(
                pairing_id=pairing_id,
                binding=binding,
                composite=composite,
                browser_capability=browser_capability,
                expires_monotonic=now + PAIRING_TTL_SECONDS,
            )

    def validate(
        self,
        pairing_id: str,
        *,
        browser_capability: RegenerationBrowserCapability,
        composite: SteamBrowserResearchComposite,
    ) -> RegenerationBrowserPairingContext:
        now = self._monotonic_clock()
        with self._lock:
            self._cleanup(now)
            context = self._contexts.get(pairing_id)
            if (
                context is None
                or context.browser_capability != browser_capability
                or context.composite != composite
            ):
                raise RegenerationIntentCoordinator._stale()
            return context

    def consume(self, pairing_id: str) -> RegenerationBrowserPairingContext:
        now = self._monotonic_clock()
        with self._lock:
            self._cleanup(now)
            context = self._contexts.pop(pairing_id, None)
            if context is None:
                raise RegenerationIntentCoordinator._stale()
            return context

    def cancel(self, pairing_id: str) -> None:
        with self._lock:
            self._contexts.pop(pairing_id, None)

    def _cleanup(self, now: float) -> None:
        expired = [
            pairing_id
            for pairing_id, context in self._contexts.items()
            if now >= context.expires_monotonic
        ]
        for pairing_id in expired:
            del self._contexts[pairing_id]


def execution_kind_for_operation(
    operation: EligibleAutomaticReportOperation,
) -> tuple[RegenerationExecutionKind, RegenerationBrowserCapability | None]:
    if operation in _DIRECT_OPERATIONS:
        return "direct", None
    capability = _BROWSER_CAPABILITIES.get(operation)
    if capability is None:
        raise ReportRegenerationIntentError(
            "research_report_regeneration_unavailable",
            "Same-scope regeneration is unavailable for this report.",
        )
    return "browser_assisted", capability
