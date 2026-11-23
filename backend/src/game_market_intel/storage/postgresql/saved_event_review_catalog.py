"""SC64 catalog for a separately granted review on an existing report."""

import re
from typing import Any

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import official_web_wait_catalog as before
from game_market_intel.storage.postgresql.administration_catalog import (
    EXTRA_TYPES_SQL as EXTRA_TYPES_SQL,
)
from game_market_intel.storage.postgresql.administration_catalog import (
    SCHEMA_SQL as SCHEMA_SQL,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    CatalogLimits,
    catalog_fingerprint,
)

CONTRACT = "gml-security-v64-saved-event-review"
REVISION = "r6sr0095"
FULL_SHA256 = "1e970674b926bf1ac44d49c15ab12cf9905fdc29dd3a0abe081f774c2c6f4a69"
COMPACT_SHA256 = "cd857d0baccfeda8d65f29f933dee81a16a94992b9e724d65b698091a4fa4735"

# Each new object fits below an overflow sentinel. Predecessor catalog reads
# retain their own original bounds and fingerprints.
LIMITS = CatalogLimits(144, 1200, 2360, 285, 298, 466)
RELATION_LIMIT = 428
FUNCTION_LIMIT = 465
TRIGGER_LIMIT = 54


def _successor_query(previous: str) -> str:
    old = (
        *before.LIMITS,
        before.RELATION_LIMIT,
        before.FUNCTION_LIMIT,
        before.TRIGGER_LIMIT,
    )
    new = (*LIMITS, RELATION_LIMIT, FUNCTION_LIMIT, TRIGGER_LIMIT)
    bounds = dict(zip(old, new, strict=True))
    return re.sub(
        r"(?<=LIMIT )\d+\b",
        lambda match: str(bounds.get(int(match[0]), int(match[0]))),
        previous,
    )


RELATIONS_SQL = _successor_query(before.RELATIONS_SQL)
FUNCTION_NAMES_SQL = _successor_query(before.FUNCTION_NAMES_SQL)
TRIGGERS_SQL = _successor_query(before.TRIGGERS_SQL)
CATALOG_SQL = _successor_query(before.CATALOG_SQL)
COMPACT_SQL = _successor_query(before.COMPACT_SNAPSHOT_SQL)


def snapshot(connection: Connection, *, compact: bool = False) -> dict[str, Any]:
    return before.bounded_snapshot(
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


def admit_saved_event_review_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("Saved event review catalog is incompatible.")
