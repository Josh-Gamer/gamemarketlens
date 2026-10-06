"""Exact SC17 queue tables, functions and cost-trigger admission."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.model_queue_schema import FUNCTIONS, TABLES
from game_market_intel.storage.postgresql.model_risk_catalog import (
    TRIGGERS_SQL,
    model_risk_catalog_snapshot,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.research_cost_catalog import (
    _CATALOG_TEMPLATE,
    CatalogLimits,
    catalog_fingerprint,
)

MODEL_QUEUE_SECURITY_CONTRACT = "gml-security-v17-model-queue"
MODEL_QUEUE_CATALOG_SHA256 = (
    "80997be5fc3dfe7dbaa8120c6d157e847bb81ec1e6d817ae333d2f6f984c176d"
)
CATALOG_SQL = _CATALOG_TEMPLATE.format(**CatalogLimits(3, 17, 32, 6, 5, 4)._asdict())
QUEUE_TRIGGERS_SQL = replace_once(TRIGGERS_SQL, "LIMIT 4", "LIMIT 7")


def model_queue_catalog_snapshot(connection: Connection) -> object:
    return {
        "base": model_risk_catalog_snapshot(connection),
        "model_queue": connection.execute(
            text(CATALOG_SQL),
            {"tables": list(TABLES), "functions": list(FUNCTIONS)},
        ).scalar_one(),
        "triggers": connection.execute(text(QUEUE_TRIGGERS_SQL)).scalar_one(),
    }


def admit_model_queue_catalog(connection: Connection) -> None:
    if (
        not MODEL_QUEUE_CATALOG_SHA256
        or catalog_fingerprint(model_queue_catalog_snapshot(connection))
        != MODEL_QUEUE_CATALOG_SHA256
    ):
        raise ValueError("Model queue security catalog is incompatible.")
