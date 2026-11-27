"""Exact catalog for the event reservation's single phase check."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.closed_web_fee_catalog import (
    snapshot as snapshot,
)
from game_market_intel.storage.postgresql.event_reservation_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

REVISION = "r6er0112"
FULL_SHA256 = "ec9c05cd510afefc3d2c261e2206770be72eb80831df783201c2e6955218c3cc"
COMPACT_SHA256 = "a408aba5624cddb5ae00c5611807c1b466a0f4710ae371f45fbbda6f5f8059e5"


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("Event reservation catalog differs.")
