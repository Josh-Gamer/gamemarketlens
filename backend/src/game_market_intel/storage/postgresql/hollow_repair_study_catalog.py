"""Admit the three language finals on its independently measured catalog."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.hollow_repair_study_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.saved_study_catalog import (
    snapshot as snapshot,
)

REVISION = "r6lr0122"
FULL_SHA256 = "f2ba1f3a66bb83d96c80d2b2422da4bdf2e597906515d2a1b5f3068c03c34f98"
COMPACT_SHA256 = "ad7592320864ee8b14c3bf30715c7c37f3e8dd414fe35ee7cda750fe395a3549"


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("Hollow Knight study accounting catalog differs.")
