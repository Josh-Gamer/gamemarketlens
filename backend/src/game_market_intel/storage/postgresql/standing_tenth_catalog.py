"""SC184. Verify both standing and the installed position-zero profile."""

import re
from typing import Any

import psycopg
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import position_zero_catalog as prior
from game_market_intel.storage.postgresql.position_zero_catalog import (
    Measurement as Measurement,
)
from game_market_intel.storage.postgresql.provider_catalog import definition_digest
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.standing_tenth_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.standing_tenth_upgrade import (
    REVISION as REVISION,
)

FULL_SHA256 = "a6874bc59fa052e32d5faae1ceb6f9c71512386343bb94dcb509b1e58cf3030e"
COMPACT_SHA256 = "822e4aff2d47c69a59541d6a289f7dd05624d4a8d79022bfd48453098cf27b2c"
FULL_BYTES = 6735854
DISABLED = Measurement(
    "1097c44024f30fec543a972520f927183bd33063013a2041c955e24b45ec7e59",
    "1c9b3e5f25ead79f8d1c6366111a1d91ad3a9f2565bc541cd4717e8022b8d0c2",
    6735194,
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
        raise ValueError("Missing reviewed SC184 measurements.")
    observed = snapshot(connection, compact=True)
    expected = measurements(connection)
    if (
        catalog_fingerprint(observed) != expected.compact
        or observed["catalog"]["counts"] != COUNTS
    ):
        raise ValueError("Standing tenth catalog differs.")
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
        raise ValueError("Standing tenth definitions differ.")
