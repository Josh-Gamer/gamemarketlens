"""Match the previously measured SC116 catalog without broadening any role."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.after_final_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.blind_editions_catalog import (
    CATALOG_SQL as CATALOG_SQL,
)
from game_market_intel.storage.postgresql.blind_editions_catalog import (
    COMPACT_SQL as COMPACT_SQL,
)
from game_market_intel.storage.postgresql.blind_editions_catalog import (
    EXTRA_TYPES_SQL as EXTRA_TYPES_SQL,
)
from game_market_intel.storage.postgresql.blind_editions_catalog import (
    FUNCTION_NAMES_SQL as FUNCTION_NAMES_SQL,
)
from game_market_intel.storage.postgresql.blind_editions_catalog import (
    LIMITS as LIMITS,
)
from game_market_intel.storage.postgresql.blind_editions_catalog import (
    RELATIONS_SQL as RELATIONS_SQL,
)
from game_market_intel.storage.postgresql.blind_editions_catalog import (
    SCHEMA_SQL as SCHEMA_SQL,
)
from game_market_intel.storage.postgresql.blind_editions_catalog import (
    TRIGGERS_SQL as TRIGGERS_SQL,
)
from game_market_intel.storage.postgresql.blind_editions_catalog import (
    snapshot as snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

REVISION = "r6af0147"
FULL_SHA256 = "e586487b8501da8847789a8ced38cb6be96e9591d79ca42d60a4b4f9f5cef02a"
COMPACT_SHA256 = "63b8255f3f93ad012959f6f3e6df9dc603db0d5a1bdff4fbcafc55df72a10614"


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("The after-final catalog differs.")
