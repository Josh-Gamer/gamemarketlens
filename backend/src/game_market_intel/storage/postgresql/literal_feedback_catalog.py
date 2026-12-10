"""Verify the unchanged privileges and exact SC114 catalog definitions."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.literal_feedback_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.qualified_feedback_catalog import (
    CATALOG_SQL as CATALOG_SQL,
)
from game_market_intel.storage.postgresql.qualified_feedback_catalog import (
    COMPACT_SQL as COMPACT_SQL,
)
from game_market_intel.storage.postgresql.qualified_feedback_catalog import (
    EXTRA_TYPES_SQL as EXTRA_TYPES_SQL,
)
from game_market_intel.storage.postgresql.qualified_feedback_catalog import (
    FUNCTION_NAMES_SQL as FUNCTION_NAMES_SQL,
)
from game_market_intel.storage.postgresql.qualified_feedback_catalog import (
    LIMITS as LIMITS,
)
from game_market_intel.storage.postgresql.qualified_feedback_catalog import (
    RELATIONS_SQL as RELATIONS_SQL,
)
from game_market_intel.storage.postgresql.qualified_feedback_catalog import (
    SCHEMA_SQL as SCHEMA_SQL,
)
from game_market_intel.storage.postgresql.qualified_feedback_catalog import (
    TRIGGERS_SQL as TRIGGERS_SQL,
)
from game_market_intel.storage.postgresql.qualified_feedback_catalog import (
    snapshot as snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

REVISION = "r6lf0145"
FULL_SHA256 = "cd752b5b1cdc808b1fd6ee8d2ea17fb1fbdcbb5622340b667476cdbc4d3b00ab"
COMPACT_SHA256 = "eb3b2dee4a81c27ef5639ceb3b8481d0590271765c67e03bf3df5ae826edc249"


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("The literal feedback catalog differs.")
