"""SC106 admission for the first-edition cohort and its paired readings."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.first_editions_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.remaining_finals_catalog import (
    CATALOG_SQL as CATALOG_SQL,
)
from game_market_intel.storage.postgresql.remaining_finals_catalog import (
    COMPACT_SQL as COMPACT_SQL,
)
from game_market_intel.storage.postgresql.remaining_finals_catalog import (
    EXTRA_TYPES_SQL as EXTRA_TYPES_SQL,
)
from game_market_intel.storage.postgresql.remaining_finals_catalog import (
    FUNCTION_NAMES_SQL as FUNCTION_NAMES_SQL,
)
from game_market_intel.storage.postgresql.remaining_finals_catalog import (
    LIMITS as LIMITS,
)
from game_market_intel.storage.postgresql.remaining_finals_catalog import (
    RELATIONS_SQL as RELATIONS_SQL,
)
from game_market_intel.storage.postgresql.remaining_finals_catalog import (
    SCHEMA_SQL as SCHEMA_SQL,
)
from game_market_intel.storage.postgresql.remaining_finals_catalog import (
    TRIGGERS_SQL as TRIGGERS_SQL,
)
from game_market_intel.storage.postgresql.remaining_finals_catalog import (
    snapshot as snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

REVISION = "r6fe0137"
FULL_SHA256 = "8c4d9b14e75703aa44c962088825feed4278b34b129433d32edf552fd61ba849"
COMPACT_SHA256 = "dc66e00a83f22455be0ef2e742fa4fb7a72bd831e3087e917e5434437dd93c9f"


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("The first-edition catalog differs.")
