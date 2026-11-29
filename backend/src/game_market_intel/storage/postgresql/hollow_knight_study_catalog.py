"""Admit the fixed Hollow Knight study on its independently measured catalog."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.hollow_knight_study_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.saved_study_catalog import (
    snapshot as snapshot,
)

REVISION = "r6hk0120"
FULL_SHA256 = "e0030297b6c9b1bf7fe28810616c5ec794180c43ae76a09663e136dcbc4c7598"
COMPACT_SHA256 = "31dce106ddcfae50794f647247441c3085e82cc3e3de3a977f07804452bd9569"


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("Hollow Knight study accounting catalog differs.")
