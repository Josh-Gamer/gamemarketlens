"""Admission fingerprints for the closed-original attribution finals."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.attribution_finals_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.first_editions_catalog import (
    CATALOG_SQL as CATALOG_SQL,
)
from game_market_intel.storage.postgresql.first_editions_catalog import (
    COMPACT_SQL as COMPACT_SQL,
)
from game_market_intel.storage.postgresql.first_editions_catalog import (
    EXTRA_TYPES_SQL as EXTRA_TYPES_SQL,
)
from game_market_intel.storage.postgresql.first_editions_catalog import (
    FUNCTION_NAMES_SQL as FUNCTION_NAMES_SQL,
)
from game_market_intel.storage.postgresql.first_editions_catalog import (
    LIMITS as LIMITS,
)
from game_market_intel.storage.postgresql.first_editions_catalog import (
    RELATIONS_SQL as RELATIONS_SQL,
)
from game_market_intel.storage.postgresql.first_editions_catalog import (
    SCHEMA_SQL as SCHEMA_SQL,
)
from game_market_intel.storage.postgresql.first_editions_catalog import (
    TRIGGERS_SQL as TRIGGERS_SQL,
)
from game_market_intel.storage.postgresql.first_editions_catalog import (
    snapshot as snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

REVISION = "r6ar0138"
FULL_SHA256 = "ac907bd0d171810db602ef54c5186b4f8c943ea0bf2e8f201ad1a0217f188d86"
COMPACT_SHA256 = "dd1f1634651e78b6b18a09e057ee5dc06ffbe57a8e53be4149d691e17d1c8e10"


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("The attribution final catalog differs.")
