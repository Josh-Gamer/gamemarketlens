"""Admit the independently bound Traditional Chinese language final."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.hollow_traditional_study_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.saved_study_catalog import (
    snapshot as snapshot,
)

REVISION = "r6tf0124"
FULL_SHA256 = "91a681be7e51deb8e487a1a8cb5b6629cdec72b23afb7cc9176f073ea8e33ece"
COMPACT_SHA256 = "935f3a40fb639e0f04edc2e81e6aa002e4ee1366f3382411088ce8784d06834a"


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("Hollow Knight study accounting catalog differs.")
