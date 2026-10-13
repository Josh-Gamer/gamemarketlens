"""SC32 product-deadline catalog; runtime cannot learn a new fingerprint."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.competition_catalog import (
    EXTRA_TYPES_SQL,
    RELATIONS_SQL,
    SCHEMA_SQL,
)
from game_market_intel.storage.postgresql.competition_product_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    _CATALOG_TEMPLATE,
    CatalogLimits,
    catalog_fingerprint,
)

REVISION = "r6bp0063"
# Frozen only after explicit isolated capture, never during application startup.
COMPETITION_PRODUCT_SHA256 = (
    "4a42ee732b024f6067c4707a70d975360c23e400e6cb93519426b068dd416b29"
)
LIMITS = CatalogLimits(103, 793, 1528, 210, 245, 196)
CATALOG_SQL = _CATALOG_TEMPLATE.format(**LIMITS._asdict())
FUNCTION_NAMES_SQL = """
SELECT DISTINCT p.proname FROM pg_proc p JOIN pg_namespace n
    ON n.oid=p.pronamespace WHERE n.nspname='gmi'
ORDER BY p.proname LIMIT 196
"""
TRIGGERS_SQL = """
SELECT c.relname,t.tgname,t.tgenabled,pg_get_triggerdef(t.oid)
FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid
JOIN pg_namespace n ON n.oid=c.relnamespace
WHERE n.nspname='gmi' AND NOT t.tgisinternal
ORDER BY c.relname,t.tgname LIMIT 25
"""


def competition_product_snapshot(connection: Connection) -> object:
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


def admit_competition_product_catalog(connection: Connection) -> None:
    if (
        not COMPETITION_PRODUCT_SHA256
        or catalog_fingerprint(competition_product_snapshot(connection))
        != COMPETITION_PRODUCT_SHA256
    ):
        raise ValueError("Competition product catalog is incompatible.")
