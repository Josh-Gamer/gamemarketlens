"""Verify the unchanged privileges and exact SC108 catalog definitions."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.attribution_finals_catalog import (
    CATALOG_SQL as CATALOG_SQL,
)
from game_market_intel.storage.postgresql.attribution_finals_catalog import (
    COMPACT_SQL as COMPACT_SQL,
)
from game_market_intel.storage.postgresql.attribution_finals_catalog import (
    EXTRA_TYPES_SQL as EXTRA_TYPES_SQL,
)
from game_market_intel.storage.postgresql.attribution_finals_catalog import (
    FUNCTION_NAMES_SQL as FUNCTION_NAMES_SQL,
)
from game_market_intel.storage.postgresql.attribution_finals_catalog import (
    LIMITS as LIMITS,
)
from game_market_intel.storage.postgresql.attribution_finals_catalog import (
    RELATIONS_SQL as RELATIONS_SQL,
)
from game_market_intel.storage.postgresql.attribution_finals_catalog import (
    SCHEMA_SQL as SCHEMA_SQL,
)
from game_market_intel.storage.postgresql.attribution_finals_catalog import (
    TRIGGERS_SQL as TRIGGERS_SQL,
)
from game_market_intel.storage.postgresql.attribution_finals_catalog import (
    snapshot as snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.save_feedback_upgrade import (
    CONTRACT as CONTRACT,
)

REVISION = "r6sf0139"
FULL_SHA256 = "14a7a1e1969f8f1730da09bc37e8b93cad6041ca1be390e318c69b8257db5694"
COMPACT_SHA256 = "b5cfa48764f7544a45bad645db9461a9c1a87258b8c8607669c5dbf786011972"


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("The single feedback final catalog differs.")
