"""Exact SC72 catalog bounds for the two owned market-version operations."""

import re
from typing import Any

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import request_site_catalog as previous
from game_market_intel.storage.postgresql.market_version_schema import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.official_web_wait_catalog import (
    bounded_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

REVISION = "r6md0103"

FULL_SHA256 = "6d6153fc5015337daf04ed4724446d5f48596d41f63c7a075af49674fb566c21"
COMPACT_SHA256 = "90ab1b8e68d2ebf53b567d0cdf20e7e3e6e091db45452ce58c8f1bd03c014eff"

LIMITS = previous.LIMITS._replace(
    tables=previous.LIMITS.tables + 1,
    columns=previous.LIMITS.columns + 13,
    constraints=previous.LIMITS.constraints + 23,
    indexes=previous.LIMITS.indexes + 3,
    policies=previous.LIMITS.policies + 1,
    functions=previous.LIMITS.functions + 2,
)
FUNCTION_LIMIT = previous.FUNCTION_LIMIT + 2
RELATION_LIMIT = previous.RELATION_LIMIT + 4
TRIGGER_LIMIT = previous.TRIGGER_LIMIT + 8


def _inventory(sql: str) -> str:
    bounds = dict(zip(previous.LIMITS, LIMITS, strict=True))
    bounds[previous.FUNCTION_LIMIT] = FUNCTION_LIMIT
    bounds[previous.RELATION_LIMIT] = RELATION_LIMIT
    bounds[previous.TRIGGER_LIMIT] = TRIGGER_LIMIT
    return re.sub(
        r"(?<=LIMIT )\d+\b", lambda m: str(bounds.get(int(m[0]), int(m[0]))), sql
    )


COMPACT_SQL = _inventory(previous.COMPACT_SQL)
FUNCTION_NAMES_SQL = _inventory(previous.FUNCTION_NAMES_SQL)
RELATIONS_SQL = _inventory(previous.RELATIONS_SQL)
TRIGGERS_SQL = _inventory(previous.TRIGGERS_SQL)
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
        raise ValueError("Saved market version catalog is incompatible.")
