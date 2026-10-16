"""Exact SC37 catalog for versioned strategic timing; activation is separate."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.ordinary_research_catalog import (
    ordinary_research_snapshot,
)
from game_market_intel.storage.postgresql.product_expiry_recovery_catalog import (
    CATALOG_SQL,
    EXTRA_TYPES_SQL,
    FUNCTION_NAMES_SQL,
    RELATIONS_SQL,
    SCHEMA_SQL,
    TRIGGERS_SQL,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

__all__ = [
    "CATALOG_SQL",
    "EXTRA_TYPES_SQL",
    "FUNCTION_NAMES_SQL",
    "RELATIONS_SQL",
    "SCHEMA_SQL",
    "TRIGGERS_SQL",
    "admit_strategy_timing_catalog",
]

CONTRACT = "gml-security-v37-strategy-timing"
REVISION = "r6st0068"
# Independently captured on isolated PostgreSQL 18.6; never learned at startup.
STRATEGY_TIMING_SHA256 = (
    "3dec3cf3f0f3513658d6cb8627de794a6f8da0123ea1171956be00ee16931e60"
)


def admit_strategy_timing_catalog(connection: Connection) -> None:
    if (
        not STRATEGY_TIMING_SHA256
        or catalog_fingerprint(ordinary_research_snapshot(connection))
        != STRATEGY_TIMING_SHA256
    ):
        raise ValueError("Strategic timing catalog is incompatible.")
