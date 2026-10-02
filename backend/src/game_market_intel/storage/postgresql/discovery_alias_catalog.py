"""Frozen admission for the finite source-derived alias discovery profile."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.discovery_recovery_catalog import (
    recovery_catalog_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

ALIAS_SECURITY_CONTRACT = "gml-security-v8-discovery-alias"
# Reviewed restricted PostgreSQL 18.6 projection; only six successor bodies differ.
ALIAS_CATALOG_SHA256 = (
    "80f3889b4ed616c05e46c5c1f347d9458ac9bb2ba903e38df084ab177357a183"
)


def admit_alias_catalog(connection: Connection) -> None:
    if (
        catalog_fingerprint(recovery_catalog_snapshot(connection))
        != ALIAS_CATALOG_SHA256
    ):
        raise ValueError("Discovery alias security catalog is incompatible.")
