"""Verify the successor for an unused reading amendment."""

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
from game_market_intel.storage.postgresql.reading_continuation_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

REVISION = "r6rc0153"
FULL_SHA256 = "c794d6f7638ff3e3d27a853bcdc51c5908c616053f9ab3aacd94914c49411082"
COMPACT_SHA256 = "04bc31ce9fcea59314708808af61ec203a7435fb4e7e5023bddf6aea4953a372"


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("The reading continuation catalog differs.")
