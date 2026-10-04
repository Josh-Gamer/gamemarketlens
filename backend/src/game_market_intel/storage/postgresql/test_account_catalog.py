"""Finite additive product-policy catalog, separate from unchanged SC10."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.joint_recovery_catalog import (
    admit_joint_recovery_catalog,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    _CATALOG_TEMPLATE,
    CatalogLimits,
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.test_account_schema import FUNCTIONS, TABLES

# Reviewed PostgreSQL 18.6: two tables, twelve columns, twenty-six constraints,
# five indexes, two forced-RLS policies and three narrowly granted functions.
TEST_ACCOUNT_CATALOG_SHA256 = (
    "68afa0d657935b18ecfda37bae6c60b2126c3a05f6b616780782363c9f06d956"
)
TEST_ACCOUNT_CATALOG_SQL = _CATALOG_TEMPLATE.format(
    **CatalogLimits(3, 13, 27, 6, 3, 4)._asdict()
)


def test_account_catalog_snapshot(connection: Connection) -> object:
    return connection.execute(
        text(TEST_ACCOUNT_CATALOG_SQL),
        {"tables": list(TABLES), "functions": list(FUNCTIONS)},
    ).scalar_one()


def admit_test_account_catalog(connection: Connection) -> None:
    admit_joint_recovery_catalog(connection)
    if (
        catalog_fingerprint(test_account_catalog_snapshot(connection))
        != TEST_ACCOUNT_CATALOG_SHA256
    ):
        raise ValueError("Designated test-account policy catalog is incompatible.")
