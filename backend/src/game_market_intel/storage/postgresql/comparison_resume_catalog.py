"""SC153. Verify the interrupted comparison continuation catalog."""

import re
from typing import Any

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import observer_retry_catalog as prior
from game_market_intel.storage.postgresql.comparison_resume_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.official_web_wait_catalog import (
    bounded_snapshot,
)
from game_market_intel.storage.postgresql.provider_catalog import definition_digest
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

REVISION = "r6cr0184"

# r6cr0184 / gml-security-v153-comparison-resume
FULL_SHA256, COMPACT_SHA256, FULL_BYTES, COUNTS = (
    "1285e8bc614a3698b0b173b6aa0078446c4ec31676e02af542efcd9f007467c1",
    "8f322e5701a71f8149e9910c7546b91a9c6135f3709423264f529719b5288e20",
    5_808_813,
    {
        "tables": 212,
        "columns": 1901,
        "indexes": 496,
        "policies": 379,
        "functions": 639,
        "constraints": 3668,
    },
)
LIMITS = prior.LIMITS._replace(
    tables=213, columns=1902, constraints=3669, indexes=497, policies=380, functions=640
)
FUNCTION_LIMIT = 640
RELATION_LIMIT = 710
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
        raise ValueError("Comparison resume catalog differs.")


def verify_upgrade(connection: Connection) -> None:
    compact = snapshot(connection, compact=True)
    if (
        catalog_fingerprint(compact) != COMPACT_SHA256
        or compact["catalog"]["counts"] != COUNTS
    ):
        raise ValueError("Comparison resume catalog differs.")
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
        raise ValueError("Comparison resume definitions differ.")
