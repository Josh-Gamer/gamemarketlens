"""Admit the three-item Traditional Chinese follow-up."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.saved_study_catalog import (
    snapshot as snapshot,
)
from game_market_intel.storage.postgresql.traditional_repair_upgrade import (
    CONTRACT as CONTRACT,
)

REVISION = "r6tr0126"
FULL_SHA256 = "e1a48dcf4d129b7a51a142ce6369c44d63e992dd78f5963c875457492cad2cf2"
COMPACT_SHA256 = "9a33de34ae1c43b70c29a9086608619341bb484340682c945fc44b4b733c3296"


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("Hollow Knight study accounting catalog differs.")
