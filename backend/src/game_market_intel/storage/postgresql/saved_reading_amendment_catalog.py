"""Verify the two fixed operations and their limited historical reads."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.closed_edition_reading_catalog import (
    CATALOG_SQL as CATALOG_SQL,
)
from game_market_intel.storage.postgresql.closed_edition_reading_catalog import (
    COMPACT_SQL as COMPACT_SQL,
)
from game_market_intel.storage.postgresql.closed_edition_reading_catalog import (
    EXTRA_TYPES_SQL as EXTRA_TYPES_SQL,
)
from game_market_intel.storage.postgresql.closed_edition_reading_catalog import (
    FUNCTION_NAMES_SQL as FUNCTION_NAMES_SQL,
)
from game_market_intel.storage.postgresql.closed_edition_reading_catalog import (
    LIMITS as LIMITS,
)
from game_market_intel.storage.postgresql.closed_edition_reading_catalog import (
    RELATIONS_SQL as RELATIONS_SQL,
)
from game_market_intel.storage.postgresql.closed_edition_reading_catalog import (
    SCHEMA_SQL as SCHEMA_SQL,
)
from game_market_intel.storage.postgresql.closed_edition_reading_catalog import (
    TRIGGERS_SQL as TRIGGERS_SQL,
)
from game_market_intel.storage.postgresql.closed_edition_reading_catalog import (
    snapshot as snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.saved_reading_amendment_upgrade import (
    CONTRACT as CONTRACT,
)

REVISION = "r6ra0152"
FULL_SHA256 = "76013c90abcb371658e5606d6b6d698f047ed77e4f365aab3bd693c80c61eb47"
COMPACT_SHA256 = "e21eabeea453c517227ae442405ece430805a3d68a24629ffa51a31540e28576"


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("The saved reading amendment catalog differs.")
