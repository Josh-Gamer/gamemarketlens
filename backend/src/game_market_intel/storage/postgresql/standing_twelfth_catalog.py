"""SC186. Verify both standing and the installed position-zero profile."""

import re
from typing import Any

import psycopg
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import standing_eleventh_catalog as prior
from game_market_intel.storage.postgresql.position_zero_catalog import (
    Measurement as Measurement,
)
from game_market_intel.storage.postgresql.provider_catalog import definition_digest
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.standing_twelfth_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.standing_twelfth_upgrade import (
    REVISION as REVISION,
)

FULL_SHA256 = "12e7811e351908fea31c9cd272e89e74ec6e3118e53747ed57606f9e70e5ad76"
COMPACT_SHA256 = "39111dd39c53eb0734a55f38fe0430ee9a7ee50387315e0f107a1fc3784eb803"
FULL_BYTES = 6736961
DISABLED = Measurement(
    "7670b9cbe33ac2bde922cabb8236e5e7814ff670a907fc66f3917c8c729db4c4",
    "1175a62472571f3b8e045987d669f9f8acc130f99306aa9c0aff08d28b3526d3",
    6736301,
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
snapshot = prior.snapshot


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
        raise ValueError("Missing reviewed SC186 measurements.")
    observed = snapshot(connection, compact=True)
    expected = measurements(connection)
    if (
        catalog_fingerprint(observed) != expected.compact
        or observed["catalog"]["counts"] != COUNTS
    ):
        raise ValueError("Standing twelfth catalog differs.")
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
        raise ValueError("Standing twelfth definitions differ.")
