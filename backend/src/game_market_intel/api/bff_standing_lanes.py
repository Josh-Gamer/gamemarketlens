"""Exact product reads supported by the standing observation contract."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from time import monotonic
from typing import TYPE_CHECKING, Literal
from uuid import UUID

from game_market_intel.authentication.business_session import current_authorization
from game_market_intel.identity.transport import GAMES_RESPONSE_BYTES
from game_market_intel.publication.assets import (
    MAX_IMAGE_BYTES,
    MAX_TOTAL_BYTES,
    METADATA_BYTES,
)
from game_market_intel.services.experiment_turn import Unconfirmed
from game_market_intel.storage.postgresql.standing_history import Lane as Lane
from game_market_intel.storage.postgresql.standing_observation import UNITS

if TYPE_CHECKING:
    from .bff_provider_query import GameRead
    from .bff_provider_window import Discovery

type Use = Literal["name", "identity", "profile", "image"]
type CompanionCheck = Callable[[GameRead, UUID], bool]

LANES = {lane: purpose for lane, purpose, *_ in UNITS}
USES = frozenset(LANES.values())
# Both the submitting Web service and the receiver must have more than
# this many seconds left to begin the offer write.
WRITE_MARGIN = 77


def read_lane(query: GameRead) -> Lane:
    """Never convert a name offer into a selection or share image grants."""
    if query.slot != 0 or query.target != query.game:
        raise Unconfirmed()
    if query.purpose == "profile" and query.cap <= 262_144:
        return "profile"
    if (
        query.purpose == "identity"
        and query.selected_product
        and query.cap == GAMES_RESPONSE_BYTES
    ):
        return "identity"
    if (
        query.purpose == "image"
        and query.visual_channel is not None
        and query.cap == METADATA_BYTES
    ):
        lane = query.visual_channel
        (unit,) = (entry for entry in UNITS if entry[0] == lane)
        # Each draw includes authentication and the original metadata call.
        from game_market_intel.identity.discovery_recovery import _CAPS

        control = _CAPS["token"][1] + _CAPS["validate"][1] + _CAPS["revoke"][1]
        payload = min(MAX_TOTAL_BYTES, query.images * MAX_IMAGE_BYTES)
        if unit[4] != 4 + query.images or control + query.cap + payload > unit[5]:
            raise Unconfirmed()
        return lane
    raise Unconfirmed()


@dataclass(frozen=True, slots=True, repr=False)
class CompanionLease:
    """Carry the original order cutoff past IGDB cleanup. Grants no new work."""

    binding: str
    session: UUID
    until: datetime
    stop: float

    @classmethod
    def bind(cls, query: GameRead, session: UUID, until: datetime) -> CompanionLease:
        start = monotonic()
        seconds = (until - datetime.now(UTC)).total_seconds()
        if seconds <= 0 or until > query.until or not session.int:
            raise Unconfirmed()
        return cls(query.key, session, until, start + seconds)

    def remaining(self) -> float:
        return min(
            (self.until - datetime.now(UTC)).total_seconds(), self.stop - monotonic()
        )

    def live(self) -> bool:
        return self.remaining() > 0

    def current(self, source: Discovery, query: GameRead) -> bool:
        proof = current_authorization()
        check = source.companion_current
        try:
            return (
                self.live()
                and query.key == self.binding
                and proof is not None
                and proof.owner == query.owner
                and proof.session == self.session
                and source.controller.trial == query.trial
                and query.purpose in source.window.uses
                and source.window.permits_target(query)
                and check is not None
                and source.active() is True
                and check(query, self.session) is True
                and current_authorization() is proof
                and source.window.starts
                <= datetime.now(UTC)
                < min(source.window.ends, proof.admission_deadline)
                and self.live()
            )
        except Exception:
            return False
