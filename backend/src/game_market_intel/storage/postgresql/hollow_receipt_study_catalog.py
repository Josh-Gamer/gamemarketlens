"""Admit the four-item repair with its ledger response binding."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.hollow_receipt_study_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.saved_study_catalog import (
    snapshot as snapshot,
)

REVISION = "r6rb0123"
FULL_SHA256 = "dde4308449581e5fa6c61e8559c6ace31c4951e10213e6ab561997b2a054c7b6"
COMPACT_SHA256 = "c812229f0bc4bbb14b88f9715adf307fdf589fa3bba729cf0a2293250548e086"


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("Hollow Knight study accounting catalog differs.")
