"""Check the owner-specific reading recovery contract against the frozen schema."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.reading_recovery_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.verified_reading_catalog import (
    CATALOG_SQL as CATALOG_SQL,
)
from game_market_intel.storage.postgresql.verified_reading_catalog import (
    COMPACT_SQL as COMPACT_SQL,
)
from game_market_intel.storage.postgresql.verified_reading_catalog import (
    EXTRA_TYPES_SQL as EXTRA_TYPES_SQL,
)
from game_market_intel.storage.postgresql.verified_reading_catalog import (
    FUNCTION_NAMES_SQL as FUNCTION_NAMES_SQL,
)
from game_market_intel.storage.postgresql.verified_reading_catalog import (
    LIMITS as LIMITS,
)
from game_market_intel.storage.postgresql.verified_reading_catalog import (
    RELATIONS_SQL as RELATIONS_SQL,
)
from game_market_intel.storage.postgresql.verified_reading_catalog import (
    SCHEMA_SQL as SCHEMA_SQL,
)
from game_market_intel.storage.postgresql.verified_reading_catalog import (
    TRIGGERS_SQL as TRIGGERS_SQL,
)
from game_market_intel.storage.postgresql.verified_reading_catalog import (
    snapshot as snapshot,
)

REVISION = "r6rr0155"
FULL_SHA256 = "45296c9330eec224e65a8752a4a8437adb51d350fadd1ab98fff2e6f79e7c5cf"
COMPACT_SHA256 = "e674e481f7563d32b76153442d604c4b64af8d4f8312ec66eaea7048a9fad76a"


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("The reading recovery catalog differs.")
