"""Exact catalog of the session-bound single PDF delivery."""

import re
from typing import Any

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import reviewed_reading_catalog as base
from game_market_intel.storage.postgresql import valley_redelivery_catalog as prior
from game_market_intel.storage.postgresql.official_web_wait_catalog import (
    bounded_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.valley_pdf_delivery_upgrade import (
    CONTRACT as CONTRACT,
)

REVISION = "r6pf0131"
FULL_SHA256 = "8f2e6139e7f690bc33eaaa18167270b86059df33cb66cb7351040c8d3cfd342f"
COMPACT_SHA256 = "8d92b077dca4314f7199229de77e5925d6603bbc0884cf444c11b502310573cb"
LIMITS = prior.LIMITS._replace(
    columns=prior.LIMITS.columns + 1, constraints=prior.LIMITS.constraints + 1
)


def _inventory(sql: str) -> str:
    bounds = {
        base.LIMITS.columns: LIMITS.columns,
        base.LIMITS.constraints: LIMITS.constraints,
    }
    return re.sub(
        r"(?<=LIMIT )\d+\b", lambda m: str(bounds.get(int(m[0]), int(m[0]))), sql
    )


COMPACT_SQL = _inventory(base.COMPACT_SQL)
CATALOG_SQL = _inventory(base.CATALOG_SQL)
RELATIONS_SQL = base.RELATIONS_SQL
FUNCTION_NAMES_SQL = base.FUNCTION_NAMES_SQL
TRIGGERS_SQL = base.TRIGGERS_SQL
EXTRA_TYPES_SQL = base.EXTRA_TYPES_SQL
SCHEMA_SQL = base.SCHEMA_SQL


def snapshot(connection: Connection, *, compact: bool = False) -> dict[str, Any]:
    return bounded_snapshot(
        connection,
        compact=compact,
        compact_sql=COMPACT_SQL,
        function_names_sql=FUNCTION_NAMES_SQL,
        relations_sql=RELATIONS_SQL,
        triggers_sql=TRIGGERS_SQL,
        catalog_sql=CATALOG_SQL,
        function_limit=base.FUNCTION_LIMIT,
        relation_limit=base.RELATION_LIMIT,
        trigger_limit=base.TRIGGER_LIMIT,
        limits=LIMITS,
    )


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("The bounded PDF delivery catalog differs.")
