"""Exact catalog for the empty projection and its isolated, inert counterpart."""

import re
from typing import Any, NamedTuple

import psycopg
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import standing_return_catalog as prior
from game_market_intel.storage.postgresql.official_web_wait_catalog import (
    bounded_snapshot,
)
from game_market_intel.storage.postgresql.position_zero_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.provider_catalog import definition_digest
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

REVISION = "r6pz0214"

FULL_SHA256 = "2e87e9a2c5ae0ba8745c33663dec0545d2c58a3e3fd98176b9d542e0436f6ed6"
COMPACT_SHA256 = "ddecc4dec4733a32952b840fb5e08e365c575c11238d3664f6be0eba616c9f70"
FULL_BYTES = 6734389
COUNTS = dict(
    tables=227, columns=2066, constraints=4009, indexes=539, policies=399, functions=686
)


class Measurement(NamedTuple):
    full: str
    compact: str
    size: int


# Only the loopback task database gets the inert profile. Select one group
# by the physical connection. Never select by comparing observed digests.
DISABLED = Measurement(
    "55341c9241603e114ac7edc5624735583c18319b8c76c127fe5c00187bdb4534",
    "c814d00887ab53429098f875da6acdf8f067d97bc95715355b12011eb9070033",
    6733729,
)


def measurements(connection: Connection | psycopg.Connection[Any]) -> Measurement:
    raw = (
        connection.connection.driver_connection
        if isinstance(connection, Connection)
        else connection
    )
    if not isinstance(raw, psycopg.Connection) or raw.closed:
        raise ValueError("Unconfirmed catalog connection.")
    info = raw.info
    if not info.dbname:
        raise ValueError("Missing database identity.")
    if info.dbname.startswith("gmi_g16w_"):
        if (
            re.fullmatch(r"gmi_g16w_[0-9a-f]{12}", info.dbname) is None
            or info.hostaddr != "127.0.0.1"
            or info.port != 5432
        ):
            raise ValueError("Unexpected isolated endpoint.")
        return DISABLED
    return Measurement(FULL_SHA256, COMPACT_SHA256, FULL_BYTES)


# Review expectations from the one new append-only table, six unique indexes,
# two policies and ten functions. Never obtain expectations from a live DB.
_DELTA = dict(tables=1, columns=16, constraints=33, indexes=6, policies=2, functions=10)
_EXPECT = {name: prior.COUNTS[name] + value for name, value in _DELTA.items()}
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
            raise ValueError("Ambiguous position-zero catalog limits.")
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


def _admit(connection: Connection) -> Measurement:
    if (
        COUNTS != _EXPECT
        or any(type(v) is not int for v in COUNTS.values())
        or type(FULL_BYTES) is not int
        or type(DISABLED.size) is not int
        or min(FULL_BYTES, DISABLED.size) <= prior.FULL_BYTES
        or len({FULL_SHA256, COMPACT_SHA256, DISABLED.full, DISABLED.compact}) != 4
        or any(
            not re.fullmatch(r"[0-9a-f]{64}", value)
            or value in ("0" * 64, prior.FULL_SHA256, prior.COMPACT_SHA256)
            for value in (FULL_SHA256, COMPACT_SHA256, DISABLED.full, DISABLED.compact)
        )
    ):
        raise ValueError("Missing reviewed SC183 measurements.")
    observed = snapshot(connection, compact=True)
    expected = measurements(connection)
    if (
        catalog_fingerprint(observed) != expected.compact
        or observed["catalog"]["counts"] != COUNTS
    ):
        raise ValueError("Position-zero catalog differs.")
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
        raise ValueError("Position-zero definitions differ.")
