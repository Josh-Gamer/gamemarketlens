"""Exact SC23 source scheduling catalog; SC22 remains independently admitted."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.daily_product_catalog import (
    daily_product_snapshot,
)
from game_market_intel.storage.postgresql.private_visual_schedule import admit
from game_market_intel.storage.postgresql.research_cost_catalog import (
    _CATALOG_TEMPLATE,
    CatalogLimits,
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.source_schedule_schema import TABLES as TABLES
from game_market_intel.storage.postgresql.source_schedule_upgrade import CONTRACT

SOURCE_SCHEDULE_CONTRACT = CONTRACT
# Isolated PostgreSQL 18.6 projection reviewed before runtime admission.
SOURCE_SCHEDULE_SHA256 = (
    "d61749f61c1de671a23d7764d7cf2bc51bb0fc326914a58a2b80d584bc9fed9c"
)
FUNCTIONS = (
    "source_turn_command",
    "source_parent_deadline",
    "source_dispatch_guard",
    "source_provider_unknown",
)
# Three tables, 21 columns, 46 constraints, seven indexes, six policies,
# four functions; each bounded projection includes one overflow sentinel.
CATALOG_SQL = _CATALOG_TEMPLATE.format(**CatalogLimits(4, 22, 47, 8, 7, 5)._asdict())


def source_schedule_snapshot(connection: Connection) -> object:
    return {
        "base": daily_product_snapshot(connection),
        "source_schedule": connection.execute(
            text(CATALOG_SQL),
            {"tables": list(TABLES), "functions": list(FUNCTIONS)},
        ).scalar_one(),
    }


def admit_source_schedule_catalog(connection: Connection) -> None:
    if (
        not SOURCE_SCHEDULE_SHA256
        or catalog_fingerprint(source_schedule_snapshot(connection))
        != SOURCE_SCHEDULE_SHA256
    ):
        raise ValueError("Source schedule catalog is incompatible.")
    admit(connection)
