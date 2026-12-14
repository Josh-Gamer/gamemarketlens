"""Bounded inventory of SC126. Both digests cover all predecessor objects."""

import re
from typing import Any

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import coverage_editions_catalog as prior
from game_market_intel.storage.postgresql import reviewed_reading_catalog as base
from game_market_intel.storage.postgresql.evaluation_upgrade import CONTRACT as CONTRACT
from game_market_intel.storage.postgresql.official_web_wait_catalog import (
    bounded_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

REVISION = "r6cp0157"
FULL_SHA256 = "1c0ec18aa337ae9aa5e67114a167f0293da40311ce3d69e9c93259293d635deb"
COMPACT_SHA256 = "62a8938453c1b5f39a8ba9ebe35218f230a7d70f32e7136098f69246d057dab2"

# Each bound leaves exactly one sentinel for an unexpected entry.
LIMITS = prior.LIMITS._replace(
    tables=179, columns=1539, constraints=2943, indexes=371, policies=346, functions=560
)
FUNCTION_LIMIT = 559
RELATION_LIMIT = 549
TRIGGER_LIMIT = base.TRIGGER_LIMIT


def _inventory(sql: str) -> str:
    bounds = dict(zip(prior.LIMITS, LIMITS, strict=True))
    bounds[base.FUNCTION_LIMIT] = FUNCTION_LIMIT
    bounds[base.RELATION_LIMIT] = RELATION_LIMIT
    return re.sub(
        r"(?<=LIMIT )\d+\b", lambda m: str(bounds.get(int(m[0]), int(m[0]))), sql
    )


COMPACT_SQL = _inventory(prior.COMPACT_SQL)
FUNCTION_NAMES_SQL = _inventory(prior.FUNCTION_NAMES_SQL)
RELATIONS_SQL = _inventory(prior.RELATIONS_SQL)
CATALOG_SQL = _inventory(prior.CATALOG_SQL)
TRIGGERS_SQL = prior.TRIGGERS_SQL
SCHEMA_SQL = prior.SCHEMA_SQL
EXTRA_TYPES_SQL = prior.EXTRA_TYPES_SQL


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
        raise ValueError("Controlled comparison catalog differs.")


def verify_upgrade(connection: Connection) -> None:
    admit_catalog(connection)
    if catalog_fingerprint(snapshot(connection)) != FULL_SHA256:
        raise ValueError("Controlled comparison definitions differ.")
