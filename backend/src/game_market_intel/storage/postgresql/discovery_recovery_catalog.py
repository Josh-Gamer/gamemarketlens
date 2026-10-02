"""Frozen recovery-profile admission is completed only after task-PG review."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.discovery_recovery_schema import (
    RECOVERY_TABLE,
)
from game_market_intel.storage.postgresql.private_research_catalog import (
    private_catalog_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    _CATALOG_TEMPLATE,
    CatalogLimits,
    catalog_fingerprint,
)

RECOVERY_SECURITY_CONTRACT = "gml-security-v7-discovery-recovery"
# Reviewed PostgreSQL 18.6 projection; runtime never learns this value.
RECOVERY_CATALOG_SHA256 = (
    "cea7802490046650e2920726de39a79e01a1e7abfa91c140af28887e4dfb62b2"
)
RECOVERY_CATALOG_SQL = _CATALOG_TEMPLATE.format(
    **CatalogLimits(2, 7, 14, 2, 2, 4)._asdict()
)


def recovery_catalog_snapshot(connection: Connection) -> object:
    return {
        "base": private_catalog_snapshot(connection),
        "recovery": connection.execute(
            text(RECOVERY_CATALOG_SQL),
            {
                "tables": [RECOVERY_TABLE],
                "functions": [
                    "inspect_discovery_recovery",
                    "pending_discovery_recovery",
                    "recover_discovery_operation",
                ],
            },
        ).scalar_one(),
    }


def admit_recovery_catalog(connection: Connection) -> None:
    if (
        catalog_fingerprint(recovery_catalog_snapshot(connection))
        != RECOVERY_CATALOG_SHA256
    ):
        raise ValueError("Discovery recovery security catalog is incompatible.")
