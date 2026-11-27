"""Bounded catalog of the terminal source-fee recovery functions and tables."""

import re
from typing import Any

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    formal_price_refresh_catalog as previous,
)
from game_market_intel.storage.postgresql.closed_web_fee_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.official_web_wait_catalog import (
    bounded_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

REVISION = "r6cf0111"

# Frozen from the isolated migration, rollback and independent committed read.
FULL_SHA256 = "4f6dcd05abdb1dc15b4c58f90acc482c26e62dc3aec309fe9889c586c72ec88c"
COMPACT_SHA256 = "2f23854500ec0a6c46520586a48eaba1c867b7a6f0d301a8822833d56ef47f23"

LIMITS = previous.LIMITS._replace(
    tables=previous.LIMITS.tables + 4,
    columns=previous.LIMITS.columns + 21,
    constraints=previous.LIMITS.constraints + 37,
    indexes=previous.LIMITS.indexes + 8,
    policies=previous.LIMITS.policies + 5,
    functions=previous.LIMITS.functions + 10,
)
FUNCTION_LIMIT = previous.FUNCTION_LIMIT + 10
RELATION_LIMIT = previous.RELATION_LIMIT + 12
TRIGGER_LIMIT = previous.TRIGGER_LIMIT


def _inventory(sql: str) -> str:
    bounds = dict(zip(previous.LIMITS, LIMITS, strict=True))
    bounds[previous.FUNCTION_LIMIT] = FUNCTION_LIMIT
    bounds[previous.RELATION_LIMIT] = RELATION_LIMIT
    return re.sub(
        r"(?<=LIMIT )\d+\b", lambda m: str(bounds.get(int(m[0]), int(m[0]))), sql
    )


COMPACT_SQL = _inventory(previous.COMPACT_SQL)
FUNCTION_NAMES_SQL = _inventory(previous.FUNCTION_NAMES_SQL)
RELATIONS_SQL = _inventory(previous.RELATIONS_SQL)
TRIGGERS_SQL = previous.TRIGGERS_SQL
CATALOG_SQL = _inventory(previous.CATALOG_SQL)
SCHEMA_SQL = previous.SCHEMA_SQL
EXTRA_TYPES_SQL = previous.EXTRA_TYPES_SQL


def snapshot(connection: Connection, *, compact: bool = False) -> dict[str, Any]:
    return bounded_snapshot(
        connection,
        compact=compact,
        compact_sql=COMPACT_SQL,
        function_names_sql=FUNCTION_NAMES_SQL,
        relations_sql=RELATIONS_SQL,
        triggers_sql=TRIGGERS_SQL,
        catalog_sql=CATALOG_SQL,
        function_limit=FUNCTION_LIMIT,
        relation_limit=RELATION_LIMIT,
        trigger_limit=TRIGGER_LIMIT,
        limits=LIMITS,
    )


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("Terminal source fee catalog differs.")
