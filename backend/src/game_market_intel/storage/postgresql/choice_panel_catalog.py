"""SC167. Restricted R6 panel transition and independent definition checks."""

from typing import Any

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import replacement_panel_catalog as prior
from game_market_intel.storage.postgresql.choice_panel_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.official_web_wait_catalog import (
    bounded_snapshot,
)
from game_market_intel.storage.postgresql.provider_catalog import definition_digest
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

REVISION = "r6pc0198"

# r6pc0198 / gml-security-v167-choice-panel
FULL_SHA256, COMPACT_SHA256, FULL_BYTES, COUNTS = (
    "96d0abaaefd32de21036e42f5d7373648e4f0c90843abb0a7ab6b992377c2a74",
    "8a3ff5b18161ea445823ded16ed989502f4171542ff20d6ab7541cf943a763d6",
    6_289_449,
    {
        "tables": 220,
        "columns": 1990,
        "indexes": 515,
        "policies": 389,
        "functions": 659,
        "constraints": 3848,
    },
)
LIMITS = prior.LIMITS._replace(functions=prior.FUNCTION_LIMIT + 2)
FUNCTION_LIMIT = LIMITS.functions
RELATION_LIMIT = prior.RELATION_LIMIT
TRIGGER_LIMIT = prior.TRIGGER_LIMIT


def _inventory(sql: str) -> str:
    return sql.replace(f"LIMIT {prior.FUNCTION_LIMIT}", f"LIMIT {FUNCTION_LIMIT}")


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
        raise ValueError("Choice panel catalog differs.")


def verify_upgrade(connection: Connection) -> None:
    compact = snapshot(connection, compact=True)
    if (
        catalog_fingerprint(compact) != COMPACT_SHA256
        or compact["catalog"]["counts"] != COUNTS
    ):
        raise ValueError("Choice panel catalog differs.")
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
        raise ValueError("Choice panel definitions differ.")
