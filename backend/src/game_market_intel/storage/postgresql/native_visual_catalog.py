"""Frozen native artwork security profile, independently verified on PostgreSQL."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.native_visual_schema import (
    NATIVE_VISUAL_SECURITY_CONTRACT as NATIVE_VISUAL_SECURITY_CONTRACT,
)
from game_market_intel.storage.postgresql.private_research_catalog import (
    private_catalog_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

# PostgreSQL 18.6: five function bodies only; existing rows and permissions unchanged.
NATIVE_VISUAL_CATALOG_SHA256 = (
    "78bb579a47d92add353330ad250d679526b267f8174b5c3e40c65452c9817543"
)


def native_visual_catalog_snapshot(connection: Connection) -> object:
    return private_catalog_snapshot(connection)


def admit_native_visual_catalog(connection: Connection) -> None:
    if (
        catalog_fingerprint(native_visual_catalog_snapshot(connection))
        != NATIVE_VISUAL_CATALOG_SHA256
    ):
        raise ValueError("Native artwork security catalog is incompatible.")
