"""Reviewed successor profile for the explicit A-only research trial."""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.research_cost_catalog import (
    _CATALOG_TEMPLATE,
    CatalogLimits,
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.research_trial_schema import (
    TRIAL_TABLES as TRIAL_TABLES,
)

TRIAL_SECURITY_CONTRACT = "gml-security-v2-trial"
# Filled only from reviewed task-PostgreSQL migration evidence; never at startup.
TRIAL_CATALOG_SHA256 = (
    "42b9d73a9afa677432b2dd9655f9931dcee524ee1f1f5f9edb4653756531c7bf"
)
TRIAL_FUNCTIONS = frozenset(
    {
        "configure_research_trial",
        "research_trial_window",
        "research_trial_manifest",
        "research_trial_discovery_command",
        "research_cost_command_before_trial",
        "joint_source_command_before_trial",
    }
)
TRIAL_CATALOG_SQL = _CATALOG_TEMPLATE.format(
    **CatalogLimits(6, 40, 73, 8, 6, 7)._asdict()
)


def trial_catalog_snapshot(connection: Connection) -> object:
    from game_market_intel.storage.postgresql.password_recovery_catalog import (
        password_catalog_snapshot,
    )

    return {
        "base": password_catalog_snapshot(connection, revision="gml-security-v1"),
        "trial": connection.execute(
            text(TRIAL_CATALOG_SQL),
            {"tables": sorted(TRIAL_TABLES), "functions": sorted(TRIAL_FUNCTIONS)},
        ).scalar_one(),
    }


def admit_trial_catalog(connection: Connection) -> None:
    if catalog_fingerprint(trial_catalog_snapshot(connection)) != TRIAL_CATALOG_SHA256:
        raise ValueError("Research trial security catalog is incompatible.")
