"""SC103 admission for the four scoped language finals."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.scoped_final_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.valley_returned_catalog import (
    CATALOG_SQL as CATALOG_SQL,
)
from game_market_intel.storage.postgresql.valley_returned_catalog import (
    COMPACT_SQL as COMPACT_SQL,
)
from game_market_intel.storage.postgresql.valley_returned_catalog import (
    EXTRA_TYPES_SQL as EXTRA_TYPES_SQL,
)
from game_market_intel.storage.postgresql.valley_returned_catalog import (
    FUNCTION_NAMES_SQL as FUNCTION_NAMES_SQL,
)
from game_market_intel.storage.postgresql.valley_returned_catalog import (
    LIMITS as LIMITS,
)
from game_market_intel.storage.postgresql.valley_returned_catalog import (
    RELATIONS_SQL as RELATIONS_SQL,
)
from game_market_intel.storage.postgresql.valley_returned_catalog import (
    SCHEMA_SQL as SCHEMA_SQL,
)
from game_market_intel.storage.postgresql.valley_returned_catalog import (
    TRIGGERS_SQL as TRIGGERS_SQL,
)
from game_market_intel.storage.postgresql.valley_returned_catalog import (
    snapshot as snapshot,
)

REVISION = "r6sf0134"
FULL_SHA256 = "974474bd98f573dd99241d77ef44e65b59dcad11c0b009b9fafab93af1cad897"
COMPACT_SHA256 = "6cdbe98de3afa6d718c764439d96630f80947e06c15141eda54c3402ee35b342"


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("The scoped language final catalog differs.")
