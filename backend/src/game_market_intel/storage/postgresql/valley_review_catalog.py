"""Inventory of the single-report accounting and bounded reading controls."""

import re
from typing import Any

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import reviewed_reading_catalog as previous
from game_market_intel.storage.postgresql.official_web_wait_catalog import (
    bounded_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.valley_review_upgrade import (
    CONTRACT as CONTRACT,
)

REVISION = "r6sv0129"
FULL_SHA256 = "96a66361eb0baf892262965f1ad5fb188740c164535bbc814164c143fab39e2e"
COMPACT_SHA256 = "5da95411f3217055589a8d4a1cf298f335b4fcd7419151b8936dc8577a3a8374"
LIMITS = previous.LIMITS._replace(
    columns=previous.LIMITS.columns + 1, constraints=previous.LIMITS.constraints + 1
)


def _inventory(sql: str) -> str:
    bounds = {
        previous.LIMITS.columns: LIMITS.columns,
        previous.LIMITS.constraints: LIMITS.constraints,
    }
    return re.sub(
        r"(?<=LIMIT )\d+\b", lambda m: str(bounds.get(int(m[0]), int(m[0]))), sql
    )


COMPACT_SQL = _inventory(previous.COMPACT_SQL)
CATALOG_SQL = _inventory(previous.CATALOG_SQL)
FUNCTION_NAMES_SQL = previous.FUNCTION_NAMES_SQL
RELATIONS_SQL = previous.RELATIONS_SQL
TRIGGERS_SQL = previous.TRIGGERS_SQL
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
        function_limit=previous.FUNCTION_LIMIT,
        relation_limit=previous.RELATION_LIMIT,
        trigger_limit=previous.TRIGGER_LIMIT,
        limits=LIMITS,
    )


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("The single-report review catalog differs.")
