"""SC77 catalog of the controlled, owner-selected library price updates."""

import re
from typing import Any

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import paired_followup_catalog as previous
from game_market_intel.storage.postgresql.formal_price_refresh_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.official_web_wait_catalog import (
    bounded_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

REVISION = "r6fp0108"

# Frozen from the isolated migration, rollback and independent committed read.
FULL_SHA256 = "d1fce1f9a76dd189cec488cd23739542a158c3b3a5f4ab8f01c6836407de279e"
COMPACT_SHA256 = "cd5f173d78fff9800fec741356019389c2eb545e504cd1b15ac0255b839ec2ab"

LIMITS = previous.LIMITS._replace(
    tables=previous.LIMITS.tables + 2,
    columns=previous.LIMITS.columns + 9,
    constraints=previous.LIMITS.constraints + 14,
    indexes=previous.LIMITS.indexes + 5,
    policies=previous.LIMITS.policies + 8,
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
        raise ValueError("Library price update catalog differs.")
