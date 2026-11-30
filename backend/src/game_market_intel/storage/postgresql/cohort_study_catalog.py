"""Inventory verified by rollback and an independent committed snapshot."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.cohort_study_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.reviewed_reading_catalog import (
    snapshot as snapshot,
)

REVISION = "r6cg0128"
FULL_SHA256 = "fc0fee6195ab7a375d5f614c6a86ba8aac6a475125388b7f65c873df2440d60d"
COMPACT_SHA256 = "e3ac35e460d135da5c34be6c8f92433b3331419d1440f6b8a9208b8f1ea2eb1a"


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("The three-report study catalog differs.")
