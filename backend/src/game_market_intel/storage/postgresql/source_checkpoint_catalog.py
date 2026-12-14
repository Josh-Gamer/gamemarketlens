"""SC127. Bound the inventory to the exact predecessor plus projection custody."""

import re
from typing import Any

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import evaluation_catalog as prior
from game_market_intel.storage.postgresql.official_web_wait_catalog import (
    bounded_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.source_checkpoint_upgrade import (
    CONTRACT as CONTRACT,
)

REVISION = "r6sp0158"
FULL_SHA256 = "a3bd636ea06c9a438b90c4c594c1ef21743b46b95e58d0b045291ed7835ed82d"
COMPACT_SHA256 = "eefc22a3670baf6b48808a67aa6918f1cd77a3cb05c0fd93539026c65398563a"

LIMITS = prior.LIMITS._replace(
    tables=180, columns=1549, constraints=2961, indexes=372, policies=347, functions=563
)
FUNCTION_LIMIT = 562
RELATION_LIMIT = 551
TRIGGER_LIMIT = prior.TRIGGER_LIMIT


def _inventory(sql: str) -> str:
    bounds = dict(zip(prior.LIMITS, LIMITS, strict=True))
    bounds[prior.FUNCTION_LIMIT] = FUNCTION_LIMIT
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
        raise ValueError("Source checkpoint catalog differs.")


def verify_upgrade(connection: Connection) -> None:
    admit_catalog(connection)
    if catalog_fingerprint(snapshot(connection)) != FULL_SHA256:
        raise ValueError("Source checkpoint definitions differ.")
