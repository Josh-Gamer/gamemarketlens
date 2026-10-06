"""Finite SC15 projection, fixed only from reviewed isolated PostgreSQL."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.model_execution_schema import (
    FUNCTIONS,
    TABLES,
)
from game_market_intel.storage.postgresql.model_recovery_catalog import (
    model_recovery_catalog_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    _CATALOG_TEMPLATE,
    CatalogLimits,
    catalog_fingerprint,
)

MODEL_EXECUTION_SECURITY_CONTRACT = "gml-security-v15-model-execution"
MODEL_EXECUTION_CATALOG_SHA256 = (
    "6ab5f958e8ef96db86659a2d3b4ca019994be307d2156460c5bb62c2b1d11369"
)
CATALOG_SQL = _CATALOG_TEMPLATE.format(**CatalogLimits(3, 17, 34, 4, 5, 4)._asdict())


def model_execution_catalog_snapshot(connection: Connection) -> object:
    return {
        "base": model_recovery_catalog_snapshot(connection),
        "model_execution": connection.execute(
            text(CATALOG_SQL),
            {"tables": list(TABLES), "functions": list(FUNCTIONS)},
        ).scalar_one(),
    }


def admit_model_execution_catalog(connection: Connection) -> None:
    if (
        not MODEL_EXECUTION_CATALOG_SHA256
        or catalog_fingerprint(model_execution_catalog_snapshot(connection))
        != MODEL_EXECUTION_CATALOG_SHA256
    ):
        raise ValueError("Model execution security catalog is incompatible.")
