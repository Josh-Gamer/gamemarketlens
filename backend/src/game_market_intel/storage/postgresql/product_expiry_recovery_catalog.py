"""Exact SC36 catalog for restored finite product maintenance."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.administration_catalog import (
    EXTRA_TYPES_SQL,
    SCHEMA_SQL,
)
from game_market_intel.storage.postgresql.automatic_research_catalog import TRIGGERS_SQL
from game_market_intel.storage.postgresql.ordinary_research_catalog import (
    CATALOG_SQL,
    FUNCTION_NAMES_SQL,
    RELATIONS_SQL,
    ordinary_research_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

__all__ = [
    "CATALOG_SQL",
    "EXTRA_TYPES_SQL",
    "FUNCTION_NAMES_SQL",
    "RELATIONS_SQL",
    "SCHEMA_SQL",
    "TRIGGERS_SQL",
    "admit_product_expiry_catalog",
]

CONTRACT = "gml-security-v36-product-expiry"
REVISION = "r6pe0067"
# Populated only from the isolated PostgreSQL 18.6 catalog capture.
PRODUCT_EXPIRY_SHA256 = (
    "27621bb8a1224b2d33eec558425cb716dc4501827d7b233e12ee537e1f5d5884"
)


def admit_product_expiry_catalog(connection: Connection) -> None:
    if (
        not PRODUCT_EXPIRY_SHA256
        or catalog_fingerprint(ordinary_research_snapshot(connection))
        != PRODUCT_EXPIRY_SHA256
    ):
        raise ValueError("Product expiry recovery catalog is incompatible.")
