"""Verify the unchanged privileges and exact SC111 catalog definitions."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.factorio_synthesis_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.valley_passage_repair_catalog import (
    CATALOG_SQL as CATALOG_SQL,
)
from game_market_intel.storage.postgresql.valley_passage_repair_catalog import (
    COMPACT_SQL as COMPACT_SQL,
)
from game_market_intel.storage.postgresql.valley_passage_repair_catalog import (
    EXTRA_TYPES_SQL as EXTRA_TYPES_SQL,
)
from game_market_intel.storage.postgresql.valley_passage_repair_catalog import (
    FUNCTION_NAMES_SQL as FUNCTION_NAMES_SQL,
)
from game_market_intel.storage.postgresql.valley_passage_repair_catalog import (
    LIMITS as LIMITS,
)
from game_market_intel.storage.postgresql.valley_passage_repair_catalog import (
    RELATIONS_SQL as RELATIONS_SQL,
)
from game_market_intel.storage.postgresql.valley_passage_repair_catalog import (
    SCHEMA_SQL as SCHEMA_SQL,
)
from game_market_intel.storage.postgresql.valley_passage_repair_catalog import (
    TRIGGERS_SQL as TRIGGERS_SQL,
)
from game_market_intel.storage.postgresql.valley_passage_repair_catalog import (
    snapshot as snapshot,
)

REVISION = "r6fs0142"
FULL_SHA256 = "220ef619771ef03ca7a388d1c24be991b42669de9a30fe0440329c6e5eb4a5ca"
COMPACT_SHA256 = "10391ad16cd869ac9fa234e3f8e8b9ced11691701e1dd31a0856881e9b32a1e2"


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("The Factorio synthesis catalog differs.")
