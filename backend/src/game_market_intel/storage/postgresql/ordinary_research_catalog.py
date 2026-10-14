"""Exact SC35 catalog; ordinary qualification still needs explicit adoption."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.administration_catalog import (
    EXTRA_TYPES_SQL,
    SCHEMA_SQL,
)
from game_market_intel.storage.postgresql.automatic_research_catalog import (
    TRIGGERS_SQL,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    _CATALOG_TEMPLATE,
    CatalogLimits,
    catalog_fingerprint,
)

CONTRACT = "gml-security-v35-ordinary-research"
REVISION = "r5or0066"
# Exact isolated PostgreSQL 18.6 capture; each catalog bound has one sentinel.
ORDINARY_RESEARCH_SHA256 = (
    "de7bfa7ba08217c048b6b90143cc132b3a9cc1e7ebdcc2d9a8a21147c6666931"
)
LIMITS = CatalogLimits(112, 857, 1667, 222, 255, 217)
CATALOG_SQL = _CATALOG_TEMPLATE.format(**LIMITS._asdict())
RELATIONS_SQL = """
SELECT c.relname,c.relkind FROM pg_class c JOIN pg_namespace n
    ON n.oid=c.relnamespace WHERE n.nspname='gmi'
ORDER BY c.relname LIMIT 333
"""
FUNCTION_NAMES_SQL = """
SELECT DISTINCT p.proname FROM pg_proc p JOIN pg_namespace n
    ON n.oid=p.pronamespace WHERE n.nspname='gmi'
ORDER BY p.proname LIMIT 217
"""


def ordinary_research_snapshot(connection: Connection) -> object:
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


def admit_ordinary_research_catalog(connection: Connection) -> None:
    if (
        not ORDINARY_RESEARCH_SHA256
        or catalog_fingerprint(ordinary_research_snapshot(connection))
        != ORDINARY_RESEARCH_SHA256
    ):
        raise ValueError("Ordinary research catalog is incompatible.")
