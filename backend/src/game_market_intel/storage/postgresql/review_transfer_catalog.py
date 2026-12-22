"""SC145. Freeze one constrained paid review successor and its reader."""

import re
from typing import Any

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import inventory_transfer_catalog as prior
from game_market_intel.storage.postgresql.official_web_wait_catalog import (
    bounded_snapshot,
)
from game_market_intel.storage.postgresql.provider_catalog import definition_digest
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.review_transfer_upgrade import (
    CONTRACT as CONTRACT,
)

REVISION = "r6rt0176"

# r6rt0176 / gml-security-v145-review-transfer
FULL_SHA256, COMPACT_SHA256, FULL_BYTES, COUNTS = (
    "cd7e8e4a90f38cc12d2ae1da66082c6b751996134ce4e66aba76124af1cec21b",
    "bceadce347038847582a8d8ab696af39b1b8e95f05efd3eb27a759f6a1ec6bdd",
    5_295_901,
    {
        "tables": 208,
        "columns": 1858,
        "indexes": 482,
        "policies": 375,
        "functions": 626,
        "constraints": 3583,
    },
)

LIMITS = prior.LIMITS._replace(columns=1859, constraints=3584, functions=627)
FUNCTION_LIMIT = 626
RELATION_LIMIT = prior.RELATION_LIMIT
TRIGGER_LIMIT = prior.TRIGGER_LIMIT


def _inventory(sql: str) -> str:
    bounds = dict(zip(prior.LIMITS, LIMITS, strict=True))
    bounds[prior.FUNCTION_LIMIT] = FUNCTION_LIMIT
    return re.sub(
        r"(?<=LIMIT )\d+\b", lambda m: str(bounds.get(int(m[0]), int(m[0]))), sql
    )


COMPACT_SQL = _inventory(prior.COMPACT_SQL)
FUNCTION_NAMES_SQL = _inventory(prior.FUNCTION_NAMES_SQL)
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
        raise ValueError("Review transfer catalog differs.")


def verify_upgrade(connection: Connection) -> None:
    compact = snapshot(connection, compact=True)
    if (
        catalog_fingerprint(compact) != COMPACT_SHA256
        or compact["catalog"]["counts"] != COUNTS
    ):
        raise ValueError("Review transfer catalog differs.")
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
        raise ValueError("Review transfer definitions differ.")
