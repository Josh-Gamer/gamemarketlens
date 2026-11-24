"""Exact catalog for the per-device session successor of SC66."""

from typing import Any

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import saved_event_review_catalog as before
from game_market_intel.storage.postgresql.administration_catalog import (
    EXTRA_TYPES_SQL as EXTRA_TYPES_SQL,
)
from game_market_intel.storage.postgresql.administration_catalog import (
    SCHEMA_SQL as SCHEMA_SQL,
)
from game_market_intel.storage.postgresql.official_web_wait_catalog import (
    bounded_snapshot,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

CONTRACT = "gml-security-v67-device-sessions"
REVISION = "r6ds0098"
FULL_SHA256 = "b1aaeedad937eb874e7ffbca20b3f97eb2e973831eae665170c17a52fba2e77b"
COMPACT_SHA256 = "3df41834a20ea08720b4e8e11c3bd55158b4140d24e2d10614e938899d9b8b36"

# One new name and one signature. Retain each predecessor overflow sentinel.
LIMITS = before.LIMITS._replace(functions=before.LIMITS.functions + 1)
FUNCTION_LIMIT = before.FUNCTION_LIMIT + 1
RELATION_LIMIT = before.RELATION_LIMIT
TRIGGER_LIMIT = before.TRIGGER_LIMIT
RELATIONS_SQL = before.RELATIONS_SQL
TRIGGERS_SQL = before.TRIGGERS_SQL


def _extend_inventory(query: str, ordering: str, previous: int, current: int) -> str:
    return replace_once(
        query, f"{ordering} LIMIT {previous}", f"{ordering} LIMIT {current}"
    )


_NAMES = "ORDER BY p.proname"
_SIGNATURES = "ORDER BY p.proname,oidvectortypes(p.proargtypes)"
FUNCTION_NAMES_SQL = _extend_inventory(
    before.FUNCTION_NAMES_SQL, _NAMES, before.FUNCTION_LIMIT, FUNCTION_LIMIT
)
CATALOG_SQL = _extend_inventory(
    before.CATALOG_SQL, _SIGNATURES, before.LIMITS.functions, LIMITS.functions
)
COMPACT_SQL = _extend_inventory(
    _extend_inventory(
        before.COMPACT_SQL, _NAMES, before.FUNCTION_LIMIT, FUNCTION_LIMIT
    ),
    _SIGNATURES,
    before.LIMITS.functions,
    LIMITS.functions,
)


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


def admit_device_session_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("Device session catalog is incompatible.")
