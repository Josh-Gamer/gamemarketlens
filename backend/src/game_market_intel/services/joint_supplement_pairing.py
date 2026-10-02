"""One finite C17 pairing ledger for every admitted native game identity."""

from __future__ import annotations

import hashlib
import hmac
import secrets
import threading
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from typing import Literal

from game_market_intel.authentication.business_session import (
    BusinessSessionAuthorization,
)
from game_market_intel.services.joint_supplement_contract import JointSteamRequest
from game_market_intel.services.steam_browser_handoff import (
    PAIRING_TTL_SECONDS,
    SteamBrowserHandoffError,
)


@dataclass(frozen=True, repr=False)
class SupplementPair:
    pairing_id: str
    pairing_token: str = field(repr=False)
    bridge_nonce: str
    expires_at: datetime


@dataclass(frozen=True, repr=False)
class _Entry:
    proof: BusinessSessionAuthorization
    scope_sha256: str
    previous_report_id: str | None
    token_digest: bytes
    bridge_nonce: str
    expires_at: datetime
    expires_monotonic: float
    state: Literal["waiting", "consumed", "cancelled"] = "waiting"


class JointSupplementPairings:
    """Same-session, one-shot, no renewal; at most 32 waiting/used entries."""

    def __init__(
        self,
        clock: Callable[[], datetime],
        monotonic_clock: Callable[[], float],
    ) -> None:
        self._clock, self._monotonic = clock, monotonic_clock
        self._entries: dict[str, _Entry] = {}
        self._lock = threading.Lock()

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()

    def act(
        self,
        proof: BusinessSessionAuthorization,
        scope_sha256: str,
        previous_report_id: str | None,
        request: JointSteamRequest,
    ) -> SupplementPair | None:
        now, elapsed = self._clock(), self._monotonic()
        with self._lock:
            self._entries = {
                key: entry
                for key, entry in self._entries.items()
                if now < entry.expires_at and elapsed < entry.expires_monotonic
            }
            if request.handoff_stage == "begin":
                self._entries = {
                    key: entry
                    for key, entry in self._entries.items()
                    if entry.proof != proof
                }
                if len(self._entries) >= 32:
                    raise SteamBrowserHandoffError(
                        "research_report_busy",
                        "The bounded supplement registry is full.",
                    )
                for _ in range(8):
                    pairing_id = secrets.token_urlsafe(16)
                    if pairing_id not in self._entries:
                        break
                else:
                    raise RuntimeError("Supplement pairing ID collision.")
                token, nonce = secrets.token_urlsafe(32), secrets.token_urlsafe(16)
                expires_at = min(
                    now + timedelta(seconds=PAIRING_TTL_SECONDS),
                    proof.admission_deadline,
                )
                self._entries[pairing_id] = _Entry(
                    proof,
                    scope_sha256,
                    previous_report_id,
                    hashlib.sha256(token.encode("ascii")).digest(),
                    nonce,
                    expires_at,
                    elapsed + (expires_at - now).total_seconds(),
                )
                return SupplementPair(pairing_id, token, nonce, expires_at)
            entry = self._entries.get(request.pairing_id)
            if (
                entry is None
                or entry.proof != proof
                or entry.scope_sha256 != scope_sha256
                or entry.previous_report_id != previous_report_id
                or entry.bridge_nonce != request.bridge_nonce
            ):
                raise SteamBrowserHandoffError(
                    "source_browser_handoff_stale",
                    "Return to GameMarketLens and explicitly prepare a new supplement.",
                )
            if not hmac.compare_digest(
                entry.token_digest,
                hashlib.sha256(request.pairing_token.encode("ascii")).digest(),
            ):
                raise SteamBrowserHandoffError(
                    "source_browser_handoff_not_eligible", "The pairing is unavailable."
                )
            if entry.state != "waiting":
                raise SteamBrowserHandoffError(
                    "source_browser_handoff_replayed",
                    "The supplement pairing was already used or cancelled.",
                )
            self._entries[request.pairing_id] = replace(
                entry,
                state="cancelled" if request.handoff_stage == "cancel" else "consumed",
            )
            return None
