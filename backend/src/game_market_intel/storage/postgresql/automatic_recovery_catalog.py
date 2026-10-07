"""Exact SC20 admission; no fallback from an altered recovery catalog."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.automatic_recovery_schema import (
    FUNCTIONS,
    TABLES,
)
from game_market_intel.storage.postgresql.cost_input_catalog import (
    cost_input_catalog_snapshot,
)
from game_market_intel.storage.postgresql.private_visual_schedule import admit
from game_market_intel.storage.postgresql.research_cost_catalog import (
    _CATALOG_TEMPLATE,
    CatalogLimits,
    catalog_fingerprint,
)

AUTOMATIC_RECOVERY_CONTRACT = "gml-security-v20-auto-recovery"
# Replaced only from the reviewed isolated PostgreSQL projection, never at startup.
AUTOMATIC_RECOVERY_SHA256 = (
    "9c448c9f6dc2df440903dddae0fecb8a355f88bb06ae9f1ca3ca6148f4128f7d"
)
CATALOG_SQL = _CATALOG_TEMPLATE.format(**CatalogLimits(5, 33, 61, 8, 9, 7)._asdict())


def automatic_recovery_snapshot(connection: Connection) -> object:
    return {
        "base": cost_input_catalog_snapshot(connection),
        "automatic_recovery": connection.execute(
            text(CATALOG_SQL),
            {"tables": list(TABLES), "functions": list(FUNCTIONS)},
        ).scalar_one(),
    }


def admit_automatic_recovery(connection: Connection) -> None:
    if (
        not AUTOMATIC_RECOVERY_SHA256
        or catalog_fingerprint(automatic_recovery_snapshot(connection))
        != AUTOMATIC_RECOVERY_SHA256
    ):
        raise ValueError("Automatic model recovery catalog is incompatible.")
    admit(connection)
