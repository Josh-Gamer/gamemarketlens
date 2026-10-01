"""Independent native-source security profile; admission remains fail-closed."""

from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.native_identity_schema import (
    NATIVE_SECURITY_CONTRACT as NATIVE_SECURITY_CONTRACT,
)
from game_market_intel.storage.postgresql.private_research_catalog import (
    private_catalog_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)

# PostgreSQL 18.6 task migration; every pre-existing data row was preserved.
NATIVE_CATALOG_SHA256 = (
    "492eb8d5b1c0ecf363d56722e41f505b878a39b88e2577d0d33e700cf5389baa"
)


def native_catalog_snapshot(connection: Connection) -> object:
    return private_catalog_snapshot(connection)


def admit_native_catalog(connection: Connection) -> None:
    if (
        catalog_fingerprint(native_catalog_snapshot(connection))
        != NATIVE_CATALOG_SHA256
    ):
        raise ValueError("Native research security catalog is incompatible.")
