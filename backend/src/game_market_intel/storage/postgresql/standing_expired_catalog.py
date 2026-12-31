"""SC188. Check the stopped-task guards under the unchanged SC187 inventory."""

import re
from typing import Any

import psycopg
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import standing_successions_catalog as prior
from game_market_intel.storage.postgresql.official_web_wait_catalog import (
    bounded_snapshot,
)
from game_market_intel.storage.postgresql.position_zero_catalog import (
    Measurement as Measurement,
)
from game_market_intel.storage.postgresql.provider_catalog import definition_digest
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.standing_expired_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.standing_expired_upgrade import (
    REVISION as REVISION,
)

FULL_SHA256 = "c67b26f6f80eb9fc05657a4c7a709f14ea3b584c6190c29ab8e0d82bc3a072c5"
COMPACT_SHA256 = "7c9bfaebe22c14b1658f5c06a7bea36c2602a62abc826e9b38749761ba35a7b3"
FULL_BYTES = 6752689
DISABLED = Measurement(
    "44b24d6415e39b38d34b1c2f1f020abae993e0e201b5422ddc1072e979bf8024",
    "81b8d5096fac0f901833ea36e20964e6dc67a3a2f66db79b3fbd21459ccf43a2",
    6752029,
)

COUNTS = prior.COUNTS
LIMITS = prior.LIMITS
FUNCTION_LIMIT = prior.FUNCTION_LIMIT
RELATION_LIMIT = prior.RELATION_LIMIT
TRIGGER_LIMIT = prior.TRIGGER_LIMIT
COMPACT_SQL = prior.COMPACT_SQL
FUNCTION_NAMES_SQL = prior.FUNCTION_NAMES_SQL
RELATIONS_SQL = prior.RELATIONS_SQL
CATALOG_SQL = prior.CATALOG_SQL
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


def measurements(connection: Connection | psycopg.Connection[Any]) -> Measurement:
    """Inherit the physical endpoint check, independent of observed digests."""
    if prior.measurements(connection) is prior.DISABLED:
        return DISABLED
    return Measurement(FULL_SHA256, COMPACT_SHA256, FULL_BYTES)


def _admit(connection: Connection) -> Measurement:
    pins = (FULL_SHA256, COMPACT_SHA256, DISABLED.full, DISABLED.compact)
    if (
        type(FULL_BYTES) is not int
        or type(DISABLED.size) is not int
        or FULL_BYTES <= prior.FULL_BYTES
        or DISABLED.size <= prior.DISABLED.size
        or len(set(pins)) != 4
        or any(
            not re.fullmatch(r"[0-9a-f]{64}", value)
            or value
            in (
                "0" * 64,
                prior.FULL_SHA256,
                prior.COMPACT_SHA256,
                prior.DISABLED.full,
                prior.DISABLED.compact,
            )
            for value in pins
        )
    ):
        raise ValueError("Missing reviewed SC188 measurements.")
    observed = snapshot(connection, compact=True)
    expected = measurements(connection)
    if (
        catalog_fingerprint(observed) != expected.compact
        or observed["catalog"]["counts"] != COUNTS
    ):
        raise ValueError("Stopped task catalog differs.")
    return expected


def admit_catalog(connection: Connection) -> None:
    _admit(connection)


def verify_upgrade(connection: Connection) -> None:
    expected = _admit(connection)
    actual = definition_digest(
        connection,
        COUNTS,
        function_names=FUNCTION_NAMES_SQL,
        relations_sql=RELATIONS_SQL,
        catalog=CATALOG_SQL,
        function_limit=FUNCTION_LIMIT,
        relation_limit=RELATION_LIMIT,
        expected_size=expected.size,
    )
    if actual != expected.full:
        raise ValueError("Stopped task definitions differ.")
