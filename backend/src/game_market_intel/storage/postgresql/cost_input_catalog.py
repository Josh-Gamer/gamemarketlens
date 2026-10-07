"""Exact SC19 catalog, including operator-only cost calibration interfaces."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.cost_input_schema import FUNCTIONS
from game_market_intel.storage.postgresql.model_queue_catalog import (
    model_queue_catalog_snapshot,
)
from game_market_intel.storage.postgresql.private_visual_schedule import admit
from game_market_intel.storage.postgresql.research_cost_catalog import (
    _CATALOG_TEMPLATE,
    CatalogLimits,
    catalog_fingerprint,
)

COST_INPUT_SECURITY_CONTRACT = "gml-security-v19-cost-input"
# Reviewed isolated PostgreSQL 18.6 projection: two operator-only functions.
COST_INPUT_CATALOG_SHA256 = (
    "be4201aa6cf3f67bdf360a8ebc0105637d2d2e5354edacc84f0c753de3b24c2e"
)
CATALOG_SQL = _CATALOG_TEMPLATE.format(**CatalogLimits(1, 1, 1, 1, 1, 3)._asdict())


def cost_input_catalog_snapshot(connection: Connection) -> object:
    return {
        "base": model_queue_catalog_snapshot(connection),
        "cost_input": connection.execute(
            text(CATALOG_SQL),
            {"tables": [], "functions": list(FUNCTIONS)},
        ).scalar_one(),
    }


def admit_cost_input_catalog(connection: Connection) -> None:
    if (
        not COST_INPUT_CATALOG_SHA256
        or catalog_fingerprint(cost_input_catalog_snapshot(connection))
        != COST_INPUT_CATALOG_SHA256
    ):
        raise ValueError("Cost input security catalog is incompatible.")
    admit(connection)
