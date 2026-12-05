"""Verify the unchanged privileges and exact SC109 catalog definitions."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.remaining_editions_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.save_feedback_catalog import (
    CATALOG_SQL as CATALOG_SQL,
)
from game_market_intel.storage.postgresql.save_feedback_catalog import (
    COMPACT_SQL as COMPACT_SQL,
)
from game_market_intel.storage.postgresql.save_feedback_catalog import (
    EXTRA_TYPES_SQL as EXTRA_TYPES_SQL,
)
from game_market_intel.storage.postgresql.save_feedback_catalog import (
    FUNCTION_NAMES_SQL as FUNCTION_NAMES_SQL,
)
from game_market_intel.storage.postgresql.save_feedback_catalog import (
    LIMITS as LIMITS,
)
from game_market_intel.storage.postgresql.save_feedback_catalog import (
    RELATIONS_SQL as RELATIONS_SQL,
)
from game_market_intel.storage.postgresql.save_feedback_catalog import (
    SCHEMA_SQL as SCHEMA_SQL,
)
from game_market_intel.storage.postgresql.save_feedback_catalog import (
    TRIGGERS_SQL as TRIGGERS_SQL,
)
from game_market_intel.storage.postgresql.save_feedback_catalog import (
    snapshot as snapshot,
)

REVISION = "r6re0140"
FULL_SHA256 = "d0b5a52ec9e8cbb230c0e43605b863af167d547833612f273f4d0220cfd1841b"
COMPACT_SHA256 = "90b945f51ff2db234abdee91b6e89428010bab9e2a783ba6d184694eb42264a7"


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("The remaining editions catalog differs.")
