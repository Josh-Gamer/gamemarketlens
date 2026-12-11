"""Match the measured SC119 catalog without broadening any role."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.prepublication_catalog import (
    CATALOG_SQL as CATALOG_SQL,
)
from game_market_intel.storage.postgresql.prepublication_catalog import (
    COMPACT_SQL as COMPACT_SQL,
)
from game_market_intel.storage.postgresql.prepublication_catalog import (
    EXTRA_TYPES_SQL as EXTRA_TYPES_SQL,
)
from game_market_intel.storage.postgresql.prepublication_catalog import (
    FUNCTION_NAMES_SQL as FUNCTION_NAMES_SQL,
)
from game_market_intel.storage.postgresql.prepublication_catalog import (
    LIMITS as LIMITS,
)
from game_market_intel.storage.postgresql.prepublication_catalog import (
    RELATIONS_SQL as RELATIONS_SQL,
)
from game_market_intel.storage.postgresql.prepublication_catalog import (
    SCHEMA_SQL as SCHEMA_SQL,
)
from game_market_intel.storage.postgresql.prepublication_catalog import (
    TRIGGERS_SQL as TRIGGERS_SQL,
)
from game_market_intel.storage.postgresql.prepublication_catalog import (
    snapshot as snapshot,
)
from game_market_intel.storage.postgresql.prepublication_history_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

REVISION = "r6rh0150"
FULL_SHA256 = "cc9677465b47e50e416cada5614714a174db77a47e6ca9e2125be980da89f71e"
COMPACT_SHA256 = "642f1a18a5fe54a7aa91db296e1e577c41db119b7da1d1c3e9d49ea65ea3763e"


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("The reading history catalog differs.")
