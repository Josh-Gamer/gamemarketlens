"""Verify the unchanged privileges and exact SC112 catalog definitions."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.factorio_comparison_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.factorio_synthesis_catalog import (
    CATALOG_SQL as CATALOG_SQL,
)
from game_market_intel.storage.postgresql.factorio_synthesis_catalog import (
    COMPACT_SQL as COMPACT_SQL,
)
from game_market_intel.storage.postgresql.factorio_synthesis_catalog import (
    EXTRA_TYPES_SQL as EXTRA_TYPES_SQL,
)
from game_market_intel.storage.postgresql.factorio_synthesis_catalog import (
    FUNCTION_NAMES_SQL as FUNCTION_NAMES_SQL,
)
from game_market_intel.storage.postgresql.factorio_synthesis_catalog import (
    LIMITS as LIMITS,
)
from game_market_intel.storage.postgresql.factorio_synthesis_catalog import (
    RELATIONS_SQL as RELATIONS_SQL,
)
from game_market_intel.storage.postgresql.factorio_synthesis_catalog import (
    SCHEMA_SQL as SCHEMA_SQL,
)
from game_market_intel.storage.postgresql.factorio_synthesis_catalog import (
    TRIGGERS_SQL as TRIGGERS_SQL,
)
from game_market_intel.storage.postgresql.factorio_synthesis_catalog import (
    snapshot as snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

REVISION = "r6fc0143"
FULL_SHA256 = "2e7e47b5caca242a4f05178877fb062de29c8746d4bfa3b07d6cb616af489adf"
COMPACT_SHA256 = "6d8e95a151f3314740e7cf8ad18302ed3a5c4f71806bedb0b896ab920b895ea5"


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("The corrected Factorio comparison catalog differs.")
