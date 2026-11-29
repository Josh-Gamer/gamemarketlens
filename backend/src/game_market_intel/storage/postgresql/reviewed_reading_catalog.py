"""Bounded catalog of the three immutable owner-scoped readings."""

import re
from typing import Any

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    closed_web_fee_catalog as previous,
)
from game_market_intel.storage.postgresql.official_web_wait_catalog import (
    bounded_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.reviewed_reading_schema import (
    CONTRACT as CONTRACT,
)

REVISION = "r6re0127"

# Frozen from the isolated migration, rollback and independent committed read.
FULL_SHA256 = "0647701f679aee890497b58d56e9f93bd2b3f89e6c008de1530e84a4ac13ef00"
COMPACT_SHA256 = "dbb8c4a82ebd767bfb8de7e70a00e239ab8e4c048a3e78505113b410831f5f52"

LIMITS = previous.LIMITS._replace(
    tables=previous.LIMITS.tables + 1,
    columns=previous.LIMITS.columns + 9,
    constraints=previous.LIMITS.constraints + 24,
    indexes=previous.LIMITS.indexes + 1,
    policies=previous.LIMITS.policies + 2,
    functions=previous.LIMITS.functions + 1,
)
FUNCTION_LIMIT = previous.FUNCTION_LIMIT + 1
RELATION_LIMIT = previous.RELATION_LIMIT + 2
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
        raise ValueError("Reviewed reading catalog differs.")
