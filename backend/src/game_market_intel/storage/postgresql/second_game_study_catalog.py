"""Admit the fixed second-game study on its independently measured catalog."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.saved_study_catalog import (
    snapshot as snapshot,
)
from game_market_intel.storage.postgresql.second_game_study_upgrade import (
    CONTRACT as CONTRACT,
)

REVISION = "r6sg0117"
FULL_SHA256 = "951b1e7de74a107ad8b72fe5120530bc9deb12e5393c6034bda636f6dcee2d80"
COMPACT_SHA256 = "45053d22b17a79ee7a1d97b99264c80a9fa23505b48d4f0652fae6814ae53afb"


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("Second-game study accounting catalog differs.")
