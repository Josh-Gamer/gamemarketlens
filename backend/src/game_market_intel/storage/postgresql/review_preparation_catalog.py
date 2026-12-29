"""SC175. Verify dormant preparation independently of the maintenance plan."""

import re
from typing import Any

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import standing_followon_catalog as prior
from game_market_intel.storage.postgresql.official_web_wait_catalog import (
    bounded_snapshot,
)
from game_market_intel.storage.postgresql.provider_catalog import definition_digest
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.review_preparation_upgrade import (
    CONTRACT as CONTRACT,
)

REVISION = "r6rp0206"

# Verify the committed shape without an enrollment grant or any seeded rows.
FULL_SHA256 = "45d8852265ea196aa7b0120a0f394988e0d8549098643eca48df051d1bd52074"
COMPACT_SHA256 = "986d5adbb92ae0d3cacbe456c9536de78aabc5b458ee259827c89c9c6121ffc2"
FULL_BYTES = 6_536_571
COUNTS = {
    "tables": 226,
    "columns": 2050,
    "constraints": 3976,
    "indexes": 533,
    "policies": 397,
    "functions": 676,
}
LIMITS = prior.LIMITS._replace(
    tables=prior.LIMITS.tables + 2,
    columns=prior.LIMITS.columns + 18,
    indexes=prior.LIMITS.indexes + 5,
    policies=prior.LIMITS.policies + 3,
    functions=prior.LIMITS.functions + 3,
    constraints=prior.LIMITS.constraints + 44,
)
FUNCTION_LIMIT = prior.FUNCTION_LIMIT + 3
RELATION_LIMIT = prior.RELATION_LIMIT + 7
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
        raise ValueError("Missing reviewed SC175 measurements.")
    observed = snapshot(connection, compact=True)
    if (
        catalog_fingerprint(observed) != COMPACT_SHA256
        or observed["catalog"]["counts"] != COUNTS
    ):
        raise ValueError("Review preparation catalog differs.")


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
        raise ValueError("Review preparation definitions differ.")
