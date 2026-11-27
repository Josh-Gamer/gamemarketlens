"""Frozen catalog for receipt lookup schedules sealed to the original task."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.formal_price_refresh_catalog import (
    snapshot as snapshot,
)
from game_market_intel.storage.postgresql.late_usage_wait_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

REVISION = "r6uw0110"
COMPACT_SHA256 = "fbfca379213bbdd0740469f132df25374f0cc94fca8da3a53616be763942e692"
FULL_SHA256 = "088e0d8a2bd52db2dab490ba147b691f58843b605a6ad86cba8da6ff6e4e65f7"


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("Late usage wait catalog differs.")
