"""Explicit private-access successor; never learn fingerprints at startup."""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.private_research_schema import (
    PRIVATE_FUNCTIONS,
    PRIVATE_TABLE,
)
from game_market_intel.storage.postgresql.private_research_schema import (
    PRIVATE_SECURITY_CONTRACT as PRIVATE_SECURITY_CONTRACT,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    _CATALOG_TEMPLATE,
    CatalogLimits,
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.research_trial_catalog import (
    TRIAL_FUNCTIONS,
    TRIAL_TABLES,
)

# Reviewed PostgreSQL 18.6 catalog; runtime only compares this frozen value.
PRIVATE_CATALOG_SHA256 = (
    "f8166d6deb345033e3e32b84e91e75ba63f5a714af8812da10c0f362e3cb0ba4"
)
PRIVATE_TABLES = TRIAL_TABLES | {PRIVATE_TABLE, "private_research_exclusions"}
PRIVATE_CATALOG_FUNCTIONS = TRIAL_FUNCTIONS | PRIVATE_FUNCTIONS
PRIVATE_CATALOG_SQL = _CATALOG_TEMPLATE.format(
    **CatalogLimits(8, 55, 100, 10, 8, 11)._asdict()
)


def private_catalog_snapshot(connection: Connection) -> object:
    from game_market_intel.storage.postgresql.password_recovery_catalog import (
        password_catalog_snapshot,
    )

    return {
        "base": password_catalog_snapshot(connection, revision="gml-security-v1"),
        "private": connection.execute(
            text(PRIVATE_CATALOG_SQL),
            {
                "tables": sorted(PRIVATE_TABLES),
                "functions": sorted(PRIVATE_CATALOG_FUNCTIONS),
            },
        ).scalar_one(),
    }


def admit_private_catalog(connection: Connection) -> None:
    if (
        catalog_fingerprint(private_catalog_snapshot(connection))
        != PRIVATE_CATALOG_SHA256
    ):
        raise ValueError("Private research security catalog is incompatible.")
