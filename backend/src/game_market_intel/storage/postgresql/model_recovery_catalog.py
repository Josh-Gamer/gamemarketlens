"""Exact SC14 additive catalog; never learn a fingerprint from production."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.model_recovery_schema import FUNCTIONS, TABLES
from game_market_intel.storage.postgresql.research_cost_catalog import (
    _CATALOG_TEMPLATE,
    CatalogLimits,
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.strategy_catalog import (
    strategy_catalog_snapshot,
)

MODEL_RECOVERY_SECURITY_CONTRACT = "gml-security-v14-model-recovery"
# Set only from the reviewed isolated PostgreSQL 18.6 migration projection.
MODEL_RECOVERY_CATALOG_SHA256 = (
    "c9ebe45c65abc566719ffbf1cf4ebb3c42bfc73647e2887b63685b7c1ad6079f"
)
CATALOG_SQL = _CATALOG_TEMPLATE.format(**CatalogLimits(2, 13, 26, 3, 3, 4)._asdict())


def model_recovery_catalog_snapshot(connection: Connection) -> object:
    return {
        "base": strategy_catalog_snapshot(connection),
        "model_recovery": connection.execute(
            text(CATALOG_SQL),
            {"tables": list(TABLES), "functions": list(FUNCTIONS)},
        ).scalar_one(),
    }


def admit_model_recovery_catalog(connection: Connection) -> None:
    if (
        not MODEL_RECOVERY_CATALOG_SHA256
        or catalog_fingerprint(model_recovery_catalog_snapshot(connection))
        != MODEL_RECOVERY_CATALOG_SHA256
    ):
        raise ValueError("Model recovery security catalog is incompatible.")
