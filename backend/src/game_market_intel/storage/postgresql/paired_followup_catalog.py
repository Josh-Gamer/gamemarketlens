"""SC76 catalog of the restricted follow-up for the closed paired experiment."""

import re
from typing import Any

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import price_refresh_catalog as previous
from game_market_intel.storage.postgresql.official_web_wait_catalog import (
    bounded_snapshot,
)
from game_market_intel.storage.postgresql.paired_followup_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

REVISION = "r6qf0107"

# Frozen from the isolated migration, rollback and independent committed read.
FULL_SHA256 = "2e7787fe0de15220b59cbdec3b3bb18deeb5c2de0f31603a474078ccec3e0015"
COMPACT_SHA256 = "88b1bc149ddac5b1037226c70edbb01402490045312427a3711bf41718acfa34"

LIMITS = previous.LIMITS._replace(
    tables=previous.LIMITS.tables + 1,
    columns=previous.LIMITS.columns + 27,
    constraints=previous.LIMITS.constraints + 35,
    indexes=previous.LIMITS.indexes + 3,
    policies=previous.LIMITS.policies + 1,
    functions=previous.LIMITS.functions + 3,
)
FUNCTION_LIMIT = previous.FUNCTION_LIMIT + 3
RELATION_LIMIT = previous.RELATION_LIMIT + 4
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
        raise ValueError("Paired follow-up catalog differs.")
