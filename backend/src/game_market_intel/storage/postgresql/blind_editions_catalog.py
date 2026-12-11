"""Verify the unchanged privileges and exact SC115 catalog definitions."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.blind_editions_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.literal_feedback_catalog import (
    CATALOG_SQL as CATALOG_SQL,
)
from game_market_intel.storage.postgresql.literal_feedback_catalog import (
    COMPACT_SQL as COMPACT_SQL,
)
from game_market_intel.storage.postgresql.literal_feedback_catalog import (
    EXTRA_TYPES_SQL as EXTRA_TYPES_SQL,
)
from game_market_intel.storage.postgresql.literal_feedback_catalog import (
    FUNCTION_NAMES_SQL as FUNCTION_NAMES_SQL,
)
from game_market_intel.storage.postgresql.literal_feedback_catalog import (
    LIMITS as LIMITS,
)
from game_market_intel.storage.postgresql.literal_feedback_catalog import (
    RELATIONS_SQL as RELATIONS_SQL,
)
from game_market_intel.storage.postgresql.literal_feedback_catalog import (
    SCHEMA_SQL as SCHEMA_SQL,
)
from game_market_intel.storage.postgresql.literal_feedback_catalog import (
    TRIGGERS_SQL as TRIGGERS_SQL,
)
from game_market_intel.storage.postgresql.literal_feedback_catalog import (
    snapshot as snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

REVISION = "r6be0146"
FULL_SHA256 = "4da3846e13118685cb984273a86c627c3d77edcb616ca0fbdb6bbed6086c2e8c"
COMPACT_SHA256 = "d69b7d000110a41d5e76ee216ad4959a3eec6f2373bb45e52be0f3a033835f73"


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("The blind editions catalog differs.")
