"""Verify the unchanged privileges and exact SC113 catalog definitions."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.factorio_comparison_catalog import (
    CATALOG_SQL as CATALOG_SQL,
)
from game_market_intel.storage.postgresql.factorio_comparison_catalog import (
    COMPACT_SQL as COMPACT_SQL,
)
from game_market_intel.storage.postgresql.factorio_comparison_catalog import (
    EXTRA_TYPES_SQL as EXTRA_TYPES_SQL,
)
from game_market_intel.storage.postgresql.factorio_comparison_catalog import (
    FUNCTION_NAMES_SQL as FUNCTION_NAMES_SQL,
)
from game_market_intel.storage.postgresql.factorio_comparison_catalog import (
    LIMITS as LIMITS,
)
from game_market_intel.storage.postgresql.factorio_comparison_catalog import (
    RELATIONS_SQL as RELATIONS_SQL,
)
from game_market_intel.storage.postgresql.factorio_comparison_catalog import (
    SCHEMA_SQL as SCHEMA_SQL,
)
from game_market_intel.storage.postgresql.factorio_comparison_catalog import (
    TRIGGERS_SQL as TRIGGERS_SQL,
)
from game_market_intel.storage.postgresql.factorio_comparison_catalog import (
    snapshot as snapshot,
)
from game_market_intel.storage.postgresql.qualified_feedback_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

REVISION = "r6qf0144"
FULL_SHA256 = "f87d8d24326721eec230c7280b0fdcad13cf2a45b175c2c7f388ed071494b773"
COMPACT_SHA256 = "31870cc36e7edf7c164d97da93fffd4ccf336fab0cd32fedf09035cf84b8aeed"


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("The qualified feedback catalog differs.")
