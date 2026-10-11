"""SC28 complete metadata, frozen only from reviewed isolated preparation."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.administration_catalog import (
    EXTRA_TYPES_SQL,
    SCHEMA_SQL,
    TRIGGERS_SQL,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    _CATALOG_TEMPLATE,
    CatalogLimits,
    catalog_fingerprint,
)

CONTRACT = "gml-security-v28-account-restoration"
REVISION = "r4ar0059"
# Isolated PostgreSQL18.6: 94 tables, 729 columns, 1399 constraints,
# 194 indexes, 236 policies and 168 functions; independent acceptance is required.
RESTORATION_SHA256 = "b4b6290e501d540daa26e8274462341473be4cbf42c4980f8bbca9cfe4c16235"
LIMITS = CatalogLimits(95, 730, 1400, 195, 237, 169)
CATALOG_SQL = _CATALOG_TEMPLATE.format(**LIMITS._asdict())
RELATIONS_SQL = """
SELECT c.relname,c.relkind FROM pg_class c JOIN pg_namespace n
    ON n.oid=c.relnamespace WHERE n.nspname='gmi'
ORDER BY c.relname LIMIT 290
"""
FUNCTION_NAMES_SQL = """
SELECT DISTINCT p.proname FROM pg_proc p JOIN pg_namespace n
    ON n.oid=p.pronamespace WHERE n.nspname='gmi'
ORDER BY p.proname LIMIT 169
"""


def restoration_snapshot(connection: Connection) -> object:
    relations = connection.execute(text(RELATIONS_SQL)).all()
    functions = connection.execute(text(FUNCTION_NAMES_SQL)).scalars().all()
    return {
        "relations": [list(row) for row in relations],
        "schema": [list(row) for row in connection.execute(text(SCHEMA_SQL)).all()],
        "extra_types": connection.scalar(text(EXTRA_TYPES_SQL)),
        "catalog": connection.execute(
            text(CATALOG_SQL),
            {
                "tables": [name for name, kind in relations if kind != "i"],
                "functions": list(functions),
            },
        ).scalar_one(),
        "triggers": [list(row) for row in connection.execute(text(TRIGGERS_SQL)).all()],
    }


def admit_restoration_catalog(connection: Connection) -> None:
    if (
        not RESTORATION_SHA256
        or catalog_fingerprint(restoration_snapshot(connection)) != RESTORATION_SHA256
    ):
        raise ValueError("Account restoration catalog is incompatible.")
