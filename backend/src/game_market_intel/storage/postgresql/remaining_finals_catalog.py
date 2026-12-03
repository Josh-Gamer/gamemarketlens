"""SC105 admission for four bound review receipts and their revised editions."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.remaining_finals_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.scoped_reading_catalog import (
    CATALOG_SQL as CATALOG_SQL,
)
from game_market_intel.storage.postgresql.scoped_reading_catalog import (
    COMPACT_SQL as COMPACT_SQL,
)
from game_market_intel.storage.postgresql.scoped_reading_catalog import (
    EXTRA_TYPES_SQL as EXTRA_TYPES_SQL,
)
from game_market_intel.storage.postgresql.scoped_reading_catalog import (
    FUNCTION_NAMES_SQL as FUNCTION_NAMES_SQL,
)
from game_market_intel.storage.postgresql.scoped_reading_catalog import (
    LIMITS as LIMITS,
)
from game_market_intel.storage.postgresql.scoped_reading_catalog import (
    RELATIONS_SQL as RELATIONS_SQL,
)
from game_market_intel.storage.postgresql.scoped_reading_catalog import (
    SCHEMA_SQL as SCHEMA_SQL,
)
from game_market_intel.storage.postgresql.scoped_reading_catalog import (
    TRIGGERS_SQL as TRIGGERS_SQL,
)
from game_market_intel.storage.postgresql.scoped_reading_catalog import (
    snapshot as snapshot,
)

REVISION = "r6rf0136"
FULL_SHA256 = "da1ad6a8da7c6036b88f8c677924c900a0614bfbfb2b6a4c3d3d0ff7740ba963"
COMPACT_SHA256 = "f3f8f32c9d663cb04576950c92bfa17af86eea81eeedf2f04d0ea2c3fd4cc653"


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("The remaining language final catalog differs.")
