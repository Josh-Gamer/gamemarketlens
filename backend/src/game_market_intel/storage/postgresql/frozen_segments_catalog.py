"""SC161. Frozen inputs plus the bounded segment-based review protocol."""

import re
from typing import Any

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import third_recovery_catalog as prior
from game_market_intel.storage.postgresql.frozen_segments_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.official_web_wait_catalog import (
    bounded_snapshot,
)
from game_market_intel.storage.postgresql.provider_catalog import definition_digest
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

REVISION = "r6fs0192"

# r6fs0192 / gml-security-v161-frozen-segments
FULL_SHA256, COMPACT_SHA256, FULL_BYTES, COUNTS = (
    "4ba8fa8d5e21aee42f71306006a905d0ba53cbfece402dfc276be55bdd706cae",
    "cc351e032f6de6707c49972174280261bf08c8f74cb7d8318d8ccdcaeeff6517",
    6_058_941,
    {
        "tables": 215,
        "columns": 1928,
        "indexes": 501,
        "policies": 382,
        "functions": 640,
        "constraints": 3720,
    },
)
LIMITS = prior.LIMITS._replace(columns=1929, constraints=3721)
FUNCTION_LIMIT = prior.FUNCTION_LIMIT
RELATION_LIMIT = prior.RELATION_LIMIT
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
        raise ValueError("Frozen segments catalog differs.")


def verify_upgrade(connection: Connection) -> None:
    compact = snapshot(connection, compact=True)
    if (
        catalog_fingerprint(compact) != COMPACT_SHA256
        or compact["catalog"]["counts"] != COUNTS
    ):
        raise ValueError("Frozen segments catalog differs.")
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
        raise ValueError("Frozen segments definitions differ.")
