"""Check the first-edition comparison contract against the frozen schema."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.coverage_editions_upgrade import (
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

REVISION = "r6ce0156"
FULL_SHA256 = "5083c9147f26c22749e31283a7b66b2ba95df65e7f3f2686c5978e95fe6eba09"
COMPACT_SHA256 = "7a9f13b423edc25cb1330910cd1a55c6134d859c2fd28a3d38bbd1f23e714eaa"


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("The first-edition comparison catalog differs.")
