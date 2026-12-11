"""Verify the isolated SC120 catalog with the single delivery audit column."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.closed_edition_reading_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.prepublication_history_catalog import (
    CATALOG_SQL as CATALOG_SQL,
)
from game_market_intel.storage.postgresql.prepublication_history_catalog import (
    COMPACT_SQL as COMPACT_SQL,
)
from game_market_intel.storage.postgresql.prepublication_history_catalog import (
    EXTRA_TYPES_SQL as EXTRA_TYPES_SQL,
)
from game_market_intel.storage.postgresql.prepublication_history_catalog import (
    FUNCTION_NAMES_SQL as FUNCTION_NAMES_SQL,
)
from game_market_intel.storage.postgresql.prepublication_history_catalog import (
    LIMITS as LIMITS,
)
from game_market_intel.storage.postgresql.prepublication_history_catalog import (
    RELATIONS_SQL as RELATIONS_SQL,
)
from game_market_intel.storage.postgresql.prepublication_history_catalog import (
    SCHEMA_SQL as SCHEMA_SQL,
)
from game_market_intel.storage.postgresql.prepublication_history_catalog import (
    TRIGGERS_SQL as TRIGGERS_SQL,
)
from game_market_intel.storage.postgresql.prepublication_history_catalog import (
    snapshot as snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

REVISION = "r6rd0151"
FULL_SHA256 = "16f21c6ececed41e48bfcbbf30b72d34041c8ba6c5edfcac8e933c3cac289c11"
COMPACT_SHA256 = "47be6a2cb7e70c57e25cf23883c990b6c62385dada05dd7f339f5b560824cc87"


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("The closed reading catalog differs.")
