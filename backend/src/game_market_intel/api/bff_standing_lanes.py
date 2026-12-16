"""Exact product reads supported by the standing observation contract."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Literal
from uuid import UUID

from game_market_intel.identity.transport import GAMES_RESPONSE_BYTES
from game_market_intel.publication.assets import METADATA_BYTES
from game_market_intel.services.experiment_turn import Unconfirmed
from game_market_intel.storage.postgresql.standing_history import Lane as Lane
from game_market_intel.storage.postgresql.standing_observation import UNITS

if TYPE_CHECKING:
    from .bff_provider_query import GameRead

type Use = Literal["name", "identity", "profile", "image"]
type CompanionCheck = Callable[[GameRead, UUID], bool]

LANES = {lane: purpose for lane, purpose, *_ in UNITS}
USES = frozenset(LANES.values())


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
        return query.visual_channel
    raise Unconfirmed()
