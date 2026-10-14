"""Exact SC34 catalog; continuing policy activation remains explicit data."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.administration_catalog import (
    EXTRA_TYPES_SQL,
    SCHEMA_SQL,
)
from game_market_intel.storage.postgresql.automatic_research_catalog import (
    RELATIONS_SQL,
    TRIGGERS_SQL,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    _CATALOG_TEMPLATE,
    CatalogLimits,
    catalog_fingerprint,
)

CONTRACT = "gml-security-v34-report-custody"
REVISION = "r6rc0065"
# Isolated PostgreSQL 18.6 capture; each bound includes one overflow sentinel.
REPORT_CUSTODY_SHA256 = (
    "4aab1f150a8f10b4e11710a3587fcd4e71c116b44c10a2bd207cf99b2d91ebc1"
)
LIMITS = CatalogLimits(111, 851, 1654, 220, 253, 216)
CATALOG_SQL = _CATALOG_TEMPLATE.format(**LIMITS._asdict())
FUNCTION_NAMES_SQL = """
SELECT DISTINCT p.proname FROM pg_proc p JOIN pg_namespace n
    ON n.oid=p.pronamespace WHERE n.nspname='gmi'
ORDER BY p.proname LIMIT 216
"""


def report_custody_snapshot(connection: Connection) -> object:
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


def admit_report_custody_catalog(connection: Connection) -> None:
    if (
        not REPORT_CUSTODY_SHA256
        or catalog_fingerprint(report_custody_snapshot(connection))
        != REPORT_CUSTODY_SHA256
    ):
        raise ValueError("Report custody catalog is incompatible.")
