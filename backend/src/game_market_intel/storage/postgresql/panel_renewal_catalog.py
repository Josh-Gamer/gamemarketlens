"""SC172. Verify the independently measured renewal catalog."""

from typing import Any

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import panel_blocks_catalog as prior
from game_market_intel.storage.postgresql.official_web_wait_catalog import (
    bounded_snapshot,
)
from game_market_intel.storage.postgresql.panel_renewal_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.provider_catalog import definition_digest
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

REVISION = "r6pn0203"

# r6pn0203 / gml-security-v172-panel-renewal
FULL_SHA256, COMPACT_SHA256, FULL_BYTES, COUNTS = (
    "080e44b3540d6046d7da46e8c9f2a06f09798c45657f8db546ff0c9e0722eb9e",
    "92b1a70bb4bc6a26b7b3974f4275c4521664fa85b64e6b3e28af00e0e2b92afb",
    6490530,
    {
        "tables": 223,
        "columns": 2019,
        "indexes": 523,
        "policies": 393,
        "functions": 673,
        "constraints": 3904,
    },
)
LIMITS = prior.LIMITS._replace(
    tables=prior.LIMITS.tables + 2,
    columns=prior.LIMITS.columns + 20,
    indexes=prior.LIMITS.indexes + 6,
    policies=prior.LIMITS.policies + 3,
    constraints=prior.LIMITS.constraints + 48,
    functions=prior.FUNCTION_LIMIT + 3,
)
FUNCTION_LIMIT = LIMITS.functions
RELATION_LIMIT = prior.RELATION_LIMIT + 8
TRIGGER_LIMIT = prior.TRIGGER_LIMIT


def _inventory(sql: str) -> str:
    for old, new in zip(prior.LIMITS, LIMITS, strict=True):
        sql = sql.replace(f"LIMIT {old}", f"LIMIT {new}")
    return sql.replace(f"LIMIT {prior.RELATION_LIMIT}", f"LIMIT {RELATION_LIMIT}")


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
        raise ValueError("Panel renewal catalog differs.")


def verify_upgrade(connection: Connection) -> None:
    compact = snapshot(connection, compact=True)
    if (
        catalog_fingerprint(compact) != COMPACT_SHA256
        or compact["catalog"]["counts"] != COUNTS
    ):
        raise ValueError("Panel renewal catalog differs.")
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
        raise ValueError("Panel renewal definitions differ.")
