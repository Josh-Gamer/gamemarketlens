"""SC104 admission for the bounded comparisons of closed language finals."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.scoped_final_catalog import (
    CATALOG_SQL as CATALOG_SQL,
)
from game_market_intel.storage.postgresql.scoped_final_catalog import (
    COMPACT_SQL as COMPACT_SQL,
)
from game_market_intel.storage.postgresql.scoped_final_catalog import (
    EXTRA_TYPES_SQL as EXTRA_TYPES_SQL,
)
from game_market_intel.storage.postgresql.scoped_final_catalog import (
    FUNCTION_NAMES_SQL as FUNCTION_NAMES_SQL,
)
from game_market_intel.storage.postgresql.scoped_final_catalog import (
    LIMITS as LIMITS,
)
from game_market_intel.storage.postgresql.scoped_final_catalog import (
    RELATIONS_SQL as RELATIONS_SQL,
)
from game_market_intel.storage.postgresql.scoped_final_catalog import (
    SCHEMA_SQL as SCHEMA_SQL,
)
from game_market_intel.storage.postgresql.scoped_final_catalog import (
    TRIGGERS_SQL as TRIGGERS_SQL,
)
from game_market_intel.storage.postgresql.scoped_final_catalog import (
    snapshot as snapshot,
)
from game_market_intel.storage.postgresql.scoped_reading_upgrade import (
    CONTRACT as CONTRACT,
)

REVISION = "r6rd0135"
FULL_SHA256 = "b666e4304603f2e9f7491f61cb3e2f638d929d37acc14ba68bf8b4050479331b"
COMPACT_SHA256 = "3044f3e3330b5ce30e436b4d6716c29a742585ec9f793140464c9e79aa28b612"


def admit_catalog(connection: Connection) -> None:
    if catalog_fingerprint(snapshot(connection, compact=True)) != COMPACT_SHA256:
        raise ValueError("The paired reading catalog differs.")
