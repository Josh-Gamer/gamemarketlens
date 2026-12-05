"""Verify the unchanged privileges and exact SC110 catalog definitions."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.remaining_editions_catalog import (
    CATALOG_SQL as CATALOG_SQL,
)
from game_market_intel.storage.postgresql.remaining_editions_catalog import (
    COMPACT_SQL as COMPACT_SQL,
)
from game_market_intel.storage.postgresql.remaining_editions_catalog import (
    EXTRA_TYPES_SQL as EXTRA_TYPES_SQL,
)
from game_market_intel.storage.postgresql.remaining_editions_catalog import (
    FUNCTION_NAMES_SQL as FUNCTION_NAMES_SQL,
)
from game_market_intel.storage.postgresql.remaining_editions_catalog import (
    LIMITS as LIMITS,
)
from game_market_intel.storage.postgresql.remaining_editions_catalog import (
    RELATIONS_SQL as RELATIONS_SQL,
)
from game_market_intel.storage.postgresql.remaining_editions_catalog import (
    SCHEMA_SQL as SCHEMA_SQL,
)
from game_market_intel.storage.postgresql.remaining_editions_catalog import (
    TRIGGERS_SQL as TRIGGERS_SQL,
)
from game_market_intel.storage.postgresql.remaining_editions_catalog import (
    snapshot as snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.valley_passage_upgrade import (
    CONTRACT as CONTRACT,
)

REVISION = "r6vp0141"
FULL_SHA256 = "bdc0fcb440c16a13c5b1d776ae32e60c4d5ba24fdc3d454b5fa099a3ecfe13b3"
COMPACT_SHA256 = "1081be8afe0d1e4e468089442d2f170ea5bff236bf150f516e47b9cfc68395da"


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("The revised Stardew Valley passage catalog differs.")
