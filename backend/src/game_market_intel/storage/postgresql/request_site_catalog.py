"""Bounded SC71 catalog for durable request-specific official-site receipts."""

import re
from typing import Any

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    report_stage_recovery_catalog as previous,
)
from game_market_intel.storage.postgresql.device_session_catalog import (
    COMPACT_SQL as SESSION_COMPACT_SQL,
)
from game_market_intel.storage.postgresql.official_web_wait_catalog import (
    bounded_snapshot,
)
from game_market_intel.storage.postgresql.request_site_schema import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.request_site_schema import (
    REVISION as REVISION,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

FULL_SHA256 = "cd69cf584760a3dca185a602ea24b606226653a6aa17c7ff7af6c8779018cd07"
COMPACT_SHA256 = "51cefdcdeb9ffecb567d2389caa535dcbccad9767e93b57e5fad4472cbd9f266"

LIMITS = previous.LIMITS._replace(
    tables=previous.LIMITS.tables + 1,
    columns=previous.LIMITS.columns + 10,
    constraints=previous.LIMITS.constraints + 20,
    indexes=previous.LIMITS.indexes + 1,
    policies=previous.LIMITS.policies + 1,
    functions=previous.LIMITS.functions + 1,
)
FUNCTION_LIMIT = previous.FUNCTION_LIMIT + 1
RELATION_LIMIT = previous.RELATION_LIMIT + 2
TRIGGER_LIMIT = previous.TRIGGER_LIMIT + 4


def _inventory(sql: str) -> str:
    bounds = dict(zip(previous.LIMITS, LIMITS, strict=True))
    bounds[previous.FUNCTION_LIMIT] = FUNCTION_LIMIT
    bounds[previous.RELATION_LIMIT] = RELATION_LIMIT
    bounds[previous.TRIGGER_LIMIT] = TRIGGER_LIMIT
    return re.sub(
        r"(?<=LIMIT )\d+\b", lambda m: str(bounds.get(int(m[0]), int(m[0]))), sql
    )


RELATIONS_SQL = _inventory(previous.RELATIONS_SQL)
FUNCTION_NAMES_SQL = _inventory(previous.FUNCTION_NAMES_SQL)
TRIGGERS_SQL = _inventory(previous.TRIGGERS_SQL)
CATALOG_SQL = _inventory(previous.CATALOG_SQL)
COMPACT_SQL = _inventory(previous._inventory(SESSION_COMPACT_SQL))
SCHEMA_SQL = previous.SCHEMA_SQL
EXTRA_TYPES_SQL = previous.EXTRA_TYPES_SQL


def snapshot(connection: Connection, *, compact: bool = False) -> dict[str, Any]:
    return bounded_snapshot(
        connection,
        compact=compact,
        compact_sql=COMPACT_SQL,
        function_names_sql=_inventory(previous.FUNCTION_NAMES_SQL),
        relations_sql=_inventory(previous.RELATIONS_SQL),
        triggers_sql=_inventory(previous.TRIGGERS_SQL),
        catalog_sql=_inventory(previous.CATALOG_SQL),
        function_limit=FUNCTION_LIMIT,
        relation_limit=RELATION_LIMIT,
        trigger_limit=TRIGGER_LIMIT,
        limits=LIMITS,
    )


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("Request site refresh catalog is incompatible.")
