"""SC187. Check the empty successor register and prior projection profile."""

import re
from typing import Any

import psycopg
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import standing_twelfth_catalog as prior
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
from game_market_intel.storage.postgresql.standing_successions_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.standing_successions_upgrade import (
    REVISION as REVISION,
)

FULL_SHA256 = "c104c3404552e6938fc74b82e6693731dbc6509c713bd8ab3b0dfc204cbba332"
COMPACT_SHA256 = "4b3e788bbc8c47fc10f39353878016f294008710eb9d7e5ba387a9681bec8836"
FULL_BYTES = 6748864
DISABLED = Measurement(
    "4264bb5a177c1814e1bd5cbf69ea4c54ef1949baa6fe8d0b8d515c8b867642c4",
    "c2ed7af2d733543f132e2cac5ee1e509dd9ab5b6ae2230401b0f04825e8befbe",
    6748204,
)

# One immutable successor grant, three keys, three foreign keys, ten
# validity checks, twelve NOT NULL constraints and two policies.
_DELTA = dict(tables=1, columns=12, constraints=28, indexes=3, policies=2, functions=0)
COUNTS = {k: prior.COUNTS[k] + n for k, n in _DELTA.items()}
LIMITS = prior.LIMITS._replace(
    **{name: getattr(prior.LIMITS, name) + value for name, value in _DELTA.items()}
)
FUNCTION_LIMIT = prior.FUNCTION_LIMIT + _DELTA["functions"]
RELATION_LIMIT = prior.RELATION_LIMIT + _DELTA["tables"] + _DELTA["indexes"]
TRIGGER_LIMIT = prior.TRIGGER_LIMIT


def _inventory(sql: str) -> str:
    limits: dict[int, int] = {}
    for old, new in (
        *zip(prior.LIMITS, LIMITS, strict=True),
        (prior.FUNCTION_LIMIT, FUNCTION_LIMIT),
        (prior.RELATION_LIMIT, RELATION_LIMIT),
        (prior.TRIGGER_LIMIT, TRIGGER_LIMIT),
    ):
        if limits.setdefault(old, new) != new:
            raise ValueError("Ambiguous succession catalog limits.")
    return re.sub(
        r"(?<=LIMIT )\d+\b", lambda m: str(limits.get(int(m[0]), int(m[0]))), sql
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
        raise ValueError("Missing reviewed SC187 measurements.")
    observed = snapshot(connection, compact=True)
    expected = measurements(connection)
    if (
        catalog_fingerprint(observed) != expected.compact
        or observed["catalog"]["counts"] != COUNTS
    ):
        raise ValueError("Standing succession catalog differs.")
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
        raise ValueError("Standing succession definitions differ.")
