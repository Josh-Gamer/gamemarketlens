"""Admit the fixed two-operation successor of the closed report study."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.event_reservation_catalog import (
    snapshot as snapshot,
)
from game_market_intel.storage.postgresql.postreview_upgrade import CONTRACT as CONTRACT
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

REVISION = "r6pr0113"
FULL_SHA256 = "570a606c83a02f59940c58162fd2e94b36e095123618f27dde9230c41fb9a378"
COMPACT_SHA256 = "703118bd2d8cf393d9a5d2a5f21d6dea4a5b61e53301d842585836a2118bd6b4"


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("Post-review accounting catalog differs.")
