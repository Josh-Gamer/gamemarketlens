"""Match the measured SC118 catalog without broadening any role."""

from sqlalchemy.engine import Connection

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
from game_market_intel.storage.postgresql.prepublication_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

REVISION = "r6pd0149"
FULL_SHA256 = "4a248b8475aa879f01adf66f96e0799852e580c64d5e81ad457aa5b139ec4d14"
COMPACT_SHA256 = "0b0084d73d362eab435035242de58f88cdf8884f2f976bf45e06769e217adbca"


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("The edition scope catalog differs.")
