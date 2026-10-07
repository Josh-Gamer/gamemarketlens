"""Exact SC18 successor catalog; no broad acceptance of the older fingerprint."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.model_queue_catalog import (
    model_queue_catalog_snapshot,
)
from game_market_intel.storage.postgresql.private_visual_schedule import admit
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

FINITE_RISK_SECURITY_CONTRACT = "gml-security-v18-finite-risk"
FINITE_RISK_CATALOG_SHA256 = (
    "4ba0f6e6c3df222b2e1c37bb023c44a84d9ce002322efb812ddb9d18cc737249"
)


def admit_finite_risk_catalog(connection: Connection) -> None:
    if (
        not FINITE_RISK_CATALOG_SHA256
        or catalog_fingerprint(model_queue_catalog_snapshot(connection))
        != FINITE_RISK_CATALOG_SHA256
    ):
        raise ValueError("Finite model risk security catalog is incompatible.")
    admit(connection)
