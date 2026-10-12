"""SC30 frozen complete metadata; no runtime fingerprint learning."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.administration_catalog import (
    EXTRA_TYPES_SQL as EXTRA_TYPES_SQL,
)
from game_market_intel.storage.postgresql.administration_catalog import (
    SCHEMA_SQL as SCHEMA_SQL,
)
from game_market_intel.storage.postgresql.administration_notification_catalog import (
    RELATIONS_SQL as RELATIONS_SQL,
)
from game_market_intel.storage.postgresql.administration_notification_catalog import (
    TRIGGERS_SQL as TRIGGERS_SQL,
)
from game_market_intel.storage.postgresql.daily_product_completion_upgrade import (
    CONTRACT as CONTRACT,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    _CATALOG_TEMPLATE,
    CatalogLimits,
    catalog_fingerprint,
)

REVISION = "r1bc0061"
# Preparation must freeze the independently inspected projection before adoption.
COMPLETION_SHA256 = "1c45484f3dcbc407d183cdf9e1e79443a22dbe5b42f0460e1fce23749dc0b866"
LIMITS = CatalogLimits(97, 744, 1428, 200, 239, 180)
CATALOG_SQL = _CATALOG_TEMPLATE.format(**LIMITS._asdict())
FUNCTION_NAMES_SQL = """
SELECT DISTINCT p.proname FROM pg_proc p JOIN pg_namespace n
    ON n.oid=p.pronamespace WHERE n.nspname='gmi'
ORDER BY p.proname LIMIT 180
"""


def completion_snapshot(connection: Connection) -> object:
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


def admit_completion_catalog(connection: Connection) -> None:
    if (
        not COMPLETION_SHA256
        or catalog_fingerprint(completion_snapshot(connection)) != COMPLETION_SHA256
    ):
        raise ValueError("Bound completion catalog is incompatible.")
