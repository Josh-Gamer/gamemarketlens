"""SC29 complete metadata frozen from isolated PostgreSQL18.6 preparation."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.administration_catalog import (
    EXTRA_TYPES_SQL,
    SCHEMA_SQL,
)
from game_market_intel.storage.postgresql.administration_notification_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    _CATALOG_TEMPLATE,
    CatalogLimits,
    catalog_fingerprint,
)

REVISION = "r6an0060"
NOTIFICATIONS_SHA256 = (
    "ddec6e7e11a958aaeb1aa829231ef6bd3e8cd6b7cedac7bb8fcd2e7c73d9de70"
)
# Observed: 96 tables,743 columns,1427 constraints,199 indexes,238 policies,
# 178 functions,295 relations and21 triggers. One overflow sentinel per bound.
# Independent final migration/runtime acceptance is still required.
LIMITS = CatalogLimits(97, 744, 1428, 200, 239, 179)
CATALOG_SQL = _CATALOG_TEMPLATE.format(**LIMITS._asdict())
RELATIONS_SQL = """
SELECT c.relname,c.relkind FROM pg_class c JOIN pg_namespace n
    ON n.oid=c.relnamespace WHERE n.nspname='gmi'
ORDER BY c.relname LIMIT 296
"""
FUNCTION_NAMES_SQL = """
SELECT DISTINCT p.proname FROM pg_proc p JOIN pg_namespace n
    ON n.oid=p.pronamespace WHERE n.nspname='gmi'
ORDER BY p.proname LIMIT 179
"""
TRIGGERS_SQL = """
SELECT c.relname,t.tgname,t.tgenabled,pg_get_triggerdef(t.oid)
FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid
JOIN pg_namespace n ON n.oid=c.relnamespace
WHERE n.nspname='gmi' AND NOT t.tgisinternal
ORDER BY c.relname,t.tgname LIMIT 22
"""


def notification_snapshot(connection: Connection) -> object:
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


def admit_notification_catalog(connection: Connection) -> None:
    if (
        not NOTIFICATIONS_SHA256
        or catalog_fingerprint(notification_snapshot(connection))
        != NOTIFICATIONS_SHA256
    ):
        raise ValueError("Administration notification catalog is incompatible.")
