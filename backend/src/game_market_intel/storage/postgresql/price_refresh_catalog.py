"""Exact SC75 catalog for the library price refresh."""

import re
from typing import Any

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import paired_report_catalog as previous
from game_market_intel.storage.postgresql.official_web_wait_catalog import (
    bounded_snapshot,
)
from game_market_intel.storage.postgresql.price_refresh_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

REVISION = "r6pr0106"

# Frozen from the isolated D successor installation and rollback rehearsal.
FULL_SHA256 = "180dd965415bf8f876523aa21eb9645cb5e5c1f2bee4deb466270a91dc4d5b14"
COMPACT_SHA256 = "acc6b8ab7f40fd884d952904114bc517f2f2caa90d9498d9e165047f1d55c660"

LIMITS = previous.LIMITS._replace(
    tables=previous.LIMITS.tables + 2,
    columns=previous.LIMITS.columns + 37,
    constraints=previous.LIMITS.constraints + 50,
    indexes=previous.LIMITS.indexes + 5,
    policies=previous.LIMITS.policies + 6,
    functions=previous.LIMITS.functions + 4,
)
FUNCTION_LIMIT = previous.FUNCTION_LIMIT + 4
RELATION_LIMIT = previous.RELATION_LIMIT + 7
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
        raise ValueError("Price refresh catalog differs.")
