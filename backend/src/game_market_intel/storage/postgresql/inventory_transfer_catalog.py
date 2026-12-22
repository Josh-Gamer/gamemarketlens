"""SC144. Bind one signed inventory transfer after a verified release."""

from typing import Any

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import revisit_catalog as prior
from game_market_intel.storage.postgresql.inventory_transfer_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.official_web_wait_catalog import (
    bounded_snapshot,
)
from game_market_intel.storage.postgresql.provider_catalog import definition_digest
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

REVISION = "r6it0175"
FULL_SHA256 = "9293fd0a74fc5275cf5db788bd7b54cf1026d3848152337ae46f0b794ddd749d"
COMPACT_SHA256 = "21a583145cc2f30fd72774642d808608b4d464af299d1308149f9552f06456b5"

LIMITS = prior.LIMITS._replace(columns=1858, constraints=3582)
FUNCTION_LIMIT = prior.FUNCTION_LIMIT
RELATION_LIMIT = prior.RELATION_LIMIT
TRIGGER_LIMIT = prior.TRIGGER_LIMIT


def _inventory(sql: str) -> str:
    return sql.replace("LIMIT 1857", "LIMIT 1858").replace("LIMIT 3580", "LIMIT 3582")


COMPACT_SQL = _inventory(prior.COMPACT_SQL)
FUNCTION_NAMES_SQL = prior.FUNCTION_NAMES_SQL
RELATIONS_SQL = prior.RELATIONS_SQL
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
        raise ValueError("Inventory transfer catalog differs.")


def verify_upgrade(connection: Connection) -> None:
    compact = snapshot(connection, compact=True)
    if catalog_fingerprint(compact) != COMPACT_SHA256:
        raise ValueError("Inventory transfer catalog differs.")
    actual = definition_digest(
        connection,
        compact["catalog"]["counts"],
        function_names=FUNCTION_NAMES_SQL,
        relations_sql=RELATIONS_SQL,
        catalog=CATALOG_SQL,
        function_limit=FUNCTION_LIMIT,
        relation_limit=RELATION_LIMIT,
        expected_size=5_187_683,
    )
    if actual != FULL_SHA256:
        raise ValueError("Inventory transfer definitions differ.")
