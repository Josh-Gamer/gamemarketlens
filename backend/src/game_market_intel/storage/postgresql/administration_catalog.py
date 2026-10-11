"""Complete frozen SC26 metadata; data and login names never enter admission.

All gmi tables/functions and trigger definitions are covered, including inherited
guards. The successor does not reuse truncated predecessor projections after
adding policies. Each limit includes one overflow sentinel, never runtime learning.
"""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.research_cost_catalog import (
    _CATALOG_TEMPLATE,
    CatalogLimits,
    catalog_fingerprint,
)

CONTRACT = "gml-security-v26-administration"
REVISION = "r6am0057"
# Isolated PostgreSQL18.6 capture; validated independently by the migration gate.
ADMINISTRATION_SHA256 = (
    "3a78a19fc3e49c9a9d1d987c2f430710aa3f0eaf4c305585f9282d68440d6537"
)
# Includes the independently adopted read_saved_report_image capability.
# 91 tables, 714 columns, 1365 constraints, 189 indexes, 227 policies, 165 functions.
LIMITS = CatalogLimits(92, 715, 1366, 190, 228, 166)
CATALOG_SQL = _CATALOG_TEMPLATE.format(**LIMITS._asdict())
RELATIONS_SQL = """
SELECT c.relname,c.relkind FROM pg_class c JOIN pg_namespace n
    ON n.oid=c.relnamespace WHERE n.nspname='gmi'
ORDER BY c.relname LIMIT 281
"""
FUNCTION_NAMES_SQL = """
SELECT DISTINCT p.proname FROM pg_proc p JOIN pg_namespace n
    ON n.oid=p.pronamespace WHERE n.nspname='gmi'
ORDER BY p.proname LIMIT 166
"""
TRIGGERS_SQL = """
SELECT c.relname,t.tgname,t.tgenabled,pg_get_triggerdef(t.oid)
FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid
JOIN pg_namespace n ON n.oid=c.relnamespace
WHERE n.nspname='gmi' AND NOT t.tgisinternal
ORDER BY c.relname,t.tgname LIMIT 21
"""
SCHEMA_SQL = """
SELECT pg_get_userbyid(nspowner),nspacl::text FROM pg_namespace WHERE nspname='gmi'
"""
EXTRA_TYPES_SQL = """
SELECT EXISTS(SELECT 1 FROM pg_type t JOIN pg_namespace n ON n.oid=t.typnamespace
    WHERE n.nspname='gmi' AND t.typtype<>'c' AND t.typelem=0)
"""


def administration_snapshot(connection: Connection) -> object:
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


def admit_administration_catalog(connection: Connection) -> None:
    if (
        not ADMINISTRATION_SHA256
        or catalog_fingerprint(administration_snapshot(connection))
        != ADMINISTRATION_SHA256
    ):
        raise ValueError("Administration catalog is incompatible.")
