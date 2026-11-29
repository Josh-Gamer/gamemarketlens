"""Admit the three language finals on its independently measured catalog."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.hollow_final_study_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.saved_study_catalog import (
    snapshot as snapshot,
)

REVISION = "r6lf0121"
FULL_SHA256 = "3c33399f6bafc3fc539588128ef4335bc26f35eb09b6328172d8b21eb4fd107e"
COMPACT_SHA256 = "34456928c8e37376b058a3052ad1f18ddf388efd22eac4d29b52bd4988b930e5"


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("Hollow Knight study accounting catalog differs.")
