"""SC69 catalog for restoring the original selected language and root report."""

import re
from typing import Any

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import device_session_catalog as before
from game_market_intel.storage.postgresql.official_web_wait_catalog import (
    bounded_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.saved_event_review_catalog import (
    EXTRA_TYPES_SQL as EXTRA_TYPES_SQL,
)
from game_market_intel.storage.postgresql.saved_event_review_catalog import (
    SCHEMA_SQL as SCHEMA_SQL,
)

CONTRACT = "gml-security-v69-report-stage-recovery"
REVISION = "r6rr0100"
FULL_SHA256 = "e00dccdf41509ea25eef4d6ddd72cd63bee968dd551ebb8403d31c8474c46869"
COMPACT_SHA256 = "316492850ea36aac4cd3ff654f1a8c1e96fa5bc83e2c92f91bcddd5427564941"


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("Report stage recovery catalog is incompatible.")


LIMITS = before.LIMITS._replace(
    tables=before.LIMITS.tables + 1,
    columns=before.LIMITS.columns + 7,
    constraints=before.LIMITS.constraints + 15,
    indexes=before.LIMITS.indexes + 2,
    policies=before.LIMITS.policies + 1,
    functions=before.LIMITS.functions + 5,
)
RELATION_LIMIT = before.RELATION_LIMIT + 3
FUNCTION_LIMIT = before.FUNCTION_LIMIT + 5
TRIGGER_LIMIT = before.TRIGGER_LIMIT + 2


def _inventory(sql: str) -> str:
    bounds = dict(zip(before.LIMITS, LIMITS, strict=True))
    bounds[before.FUNCTION_LIMIT] = FUNCTION_LIMIT
    bounds[before.RELATION_LIMIT] = RELATION_LIMIT
    bounds[before.TRIGGER_LIMIT] = TRIGGER_LIMIT
    return re.sub(
        r"(?<=LIMIT )\d+\b", lambda m: str(bounds.get(int(m[0]), int(m[0]))), sql
    )


RELATIONS_SQL = _inventory(before.RELATIONS_SQL)
TRIGGERS_SQL = _inventory(before.TRIGGERS_SQL)
FUNCTION_NAMES_SQL = _inventory(before.FUNCTION_NAMES_SQL)
CATALOG_SQL = _inventory(before.CATALOG_SQL)


def snapshot(connection: Connection, *, compact: bool = False) -> dict[str, Any]:
    return bounded_snapshot(
        connection,
        compact=compact,
        compact_sql=_inventory(before.COMPACT_SQL),
        function_names_sql=_inventory(before.FUNCTION_NAMES_SQL),
        relations_sql=RELATIONS_SQL,
        triggers_sql=TRIGGERS_SQL,
        catalog_sql=_inventory(before.CATALOG_SQL),
        function_limit=FUNCTION_LIMIT,
        relation_limit=RELATION_LIMIT,
        trigger_limit=TRIGGER_LIMIT,
        limits=LIMITS,
    )
