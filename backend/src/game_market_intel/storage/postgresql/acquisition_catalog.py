"""SC139. Revised acquisition clocks with the exact SC138 object inventory."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import transfer_catalog as prior
from game_market_intel.storage.postgresql.acquisition_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.provider_catalog import definition_digest
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

REVISION = "r6ac0170"
FULL_SHA256 = "c3bc1e6d26d944a72c87e7dc64deda30d2aefb917d7b11e939e2fc774a0db3cc"
COMPACT_SHA256 = "b3db927363be5dc41e7b2a8577b107645e441848a8a016a59d79e04276ffaa03"

snapshot = prior.snapshot
LIMITS = prior.LIMITS
FUNCTION_LIMIT = prior.FUNCTION_LIMIT
RELATION_LIMIT = prior.RELATION_LIMIT
FUNCTION_NAMES_SQL = prior.FUNCTION_NAMES_SQL
RELATIONS_SQL = prior.RELATIONS_SQL
CATALOG_SQL = prior.CATALOG_SQL
EXTRA_TYPES_SQL = prior.EXTRA_TYPES_SQL
SCHEMA_SQL = prior.SCHEMA_SQL
TRIGGERS_SQL = prior.TRIGGERS_SQL
TRIGGER_LIMIT = prior.TRIGGER_LIMIT
COMPACT_SQL = prior.COMPACT_SQL


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("Acquisition catalog differs.")


def verify_upgrade(connection: Connection) -> None:
    compact = snapshot(connection, compact=True)
    if catalog_fingerprint(compact) != COMPACT_SHA256:
        raise ValueError("Acquisition catalog differs.")
    actual = definition_digest(
        connection,
        compact["catalog"]["counts"],
        function_names=FUNCTION_NAMES_SQL,
        relations_sql=RELATIONS_SQL,
        catalog=CATALOG_SQL,
        function_limit=FUNCTION_LIMIT,
        relation_limit=RELATION_LIMIT,
        expected_size=4_946_076,
    )
    if actual != FULL_SHA256:
        raise ValueError("Acquisition definitions differ.")
