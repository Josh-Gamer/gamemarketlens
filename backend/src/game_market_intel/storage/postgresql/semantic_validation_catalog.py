"""Frozen SC38 semantic protocol catalog; activation remains separate."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.ordinary_research_catalog import (
    ordinary_research_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.strategy_timing_catalog import (
    CATALOG_SQL,
    EXTRA_TYPES_SQL,
    FUNCTION_NAMES_SQL,
    RELATIONS_SQL,
    SCHEMA_SQL,
    TRIGGERS_SQL,
)

__all__ = [
    "CATALOG_SQL",
    "EXTRA_TYPES_SQL",
    "FUNCTION_NAMES_SQL",
    "RELATIONS_SQL",
    "SCHEMA_SQL",
    "TRIGGERS_SQL",
    "admit_semantic_validation_catalog",
]

CONTRACT = "gml-security-v38-semantic-validation"
REVISION = "r6sv0069"
# Independently captured on isolated PostgreSQL 18.6; never learned at startup.
SEMANTIC_VALIDATION_SHA256 = (
    "22931fd99e2015b1890ea27f75475efd33f5c19db8f32715dcdaa6850e4f40df"
)


def admit_semantic_validation_catalog(connection: Connection) -> None:
    if (
        not SEMANTIC_VALIDATION_SHA256
        or catalog_fingerprint(ordinary_research_snapshot(connection))
        != SEMANTIC_VALIDATION_SHA256
    ):
        raise ValueError("Semantic validation catalog is incompatible.")
