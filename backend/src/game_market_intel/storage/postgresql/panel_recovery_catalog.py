"""SC169. Independent catalog checks for the restricted launch authority."""

import re
from typing import Any

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import panel_execution_catalog as prior
from game_market_intel.storage.postgresql.official_web_wait_catalog import (
    bounded_snapshot,
)
from game_market_intel.storage.postgresql.panel_recovery_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.provider_catalog import definition_digest
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

REVISION = "r6pr0200"

# r6pr0200 / gml-security-v169-panel-recovery
FULL_SHA256, COMPACT_SHA256, FULL_BYTES, COUNTS = (
    "eb07bcabf4608dc3be6a27e3f8522f35551695b64e8a8b9c0193f4ee203ceeee",
    "97e4f2b08f6fef9fd1b9726ba5abe152fd5b5df608415cdf6f924173814aad02",
    6_362_239,
    {
        "tables": 221,
        "columns": 1999,
        "indexes": 517,
        "policies": 390,
        "functions": 664,
        "constraints": 3868,
    },
)
LIMITS = prior.LIMITS._replace(
    tables=222, columns=2000, constraints=3880, functions=665
)
RELATION_LIMIT = prior.RELATION_LIMIT + 3
FUNCTION_LIMIT = LIMITS.functions
TRIGGER_LIMIT = prior.TRIGGER_LIMIT


def _inventory(sql: str) -> str:
    bounds = dict(zip(prior.LIMITS, LIMITS, strict=True))
    bounds[prior.RELATION_LIMIT] = RELATION_LIMIT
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
        raise ValueError("Panel recovery catalog differs.")


def verify_upgrade(connection: Connection) -> None:
    compact = snapshot(connection, compact=True)
    if (
        catalog_fingerprint(compact) != COMPACT_SHA256
        or compact["catalog"]["counts"] != COUNTS
    ):
        raise ValueError("Panel recovery catalog differs.")
    actual = definition_digest(
        connection,
        COUNTS,
        function_names=FUNCTION_NAMES_SQL,
        relations_sql=RELATIONS_SQL,
        catalog=CATALOG_SQL,
        function_limit=FUNCTION_LIMIT,
        relation_limit=RELATION_LIMIT,
        expected_size=FULL_BYTES,
    )
    if actual != FULL_SHA256:
        raise ValueError("Panel recovery definitions differ.")
