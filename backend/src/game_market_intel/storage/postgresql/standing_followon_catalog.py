"""SC174. Verify the standing continuation independently of the grant."""

import re
from typing import Any

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import panel_retirement_catalog as prior
from game_market_intel.storage.postgresql.official_web_wait_catalog import (
    bounded_snapshot,
)
from game_market_intel.storage.postgresql.provider_catalog import definition_digest
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.standing_followon_upgrade import (
    CONTRACT as CONTRACT,
)

REVISION = "r6sf0205"

# Both clean and historical measurements exclude the temporary insert grant.
FULL_SHA256 = "d3e5c6d3ec5a02cc08242d0690ccc5498072c441c7b9b0cc7d71671ab052e0bc"
COMPACT_SHA256 = "2b325208edd99ea0c8e4013af3bca5a39595856c9e88fb9fd4ac84b791c6b8cb"
FULL_BYTES = 6511738
COUNTS = {
    "tables": 224,
    "columns": 2032,
    "indexes": 528,
    "policies": 394,
    "functions": 673,
    "constraints": 3933,
}
LIMITS = prior.LIMITS._replace(
    tables=prior.LIMITS.tables + 1,
    columns=prior.LIMITS.columns + 13,
    indexes=prior.LIMITS.indexes + 5,
    policies=prior.LIMITS.policies + 1,
    constraints=prior.LIMITS.constraints + 29,
)
FUNCTION_LIMIT = prior.FUNCTION_LIMIT
RELATION_LIMIT = prior.RELATION_LIMIT + 6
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
    if (
        FULL_BYTES <= 0
        or FULL_SHA256 == COMPACT_SHA256
        or any(
            not re.fullmatch(r"[a-f0-9]{64}", value) or value == "0" * 64
            for value in (FULL_SHA256, COMPACT_SHA256)
        )
    ):
        raise ValueError("Missing reviewed SC174 measurements.")
    observed = snapshot(connection, compact=True)
    if (
        catalog_fingerprint(observed) != COMPACT_SHA256
        or observed["catalog"]["counts"] != COUNTS
    ):
        raise ValueError("Standing continuation catalog differs.")


def verify_upgrade(connection: Connection) -> None:
    admit_catalog(connection)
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
        raise ValueError("Standing continuation definitions differ.")
