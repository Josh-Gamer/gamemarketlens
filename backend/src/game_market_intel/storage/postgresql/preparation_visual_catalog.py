"""Independent, frozen preparation-artwork extension over the SC6 baseline."""

from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine

from game_market_intel.storage.postgresql.preparation_visual_schema import (
    PREPARATION_VISUAL_FUNCTION,
    PREPARATION_VISUAL_TABLE,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    _CATALOG_TEMPLATE,
    CatalogLimits,
    catalog_fingerprint,
)

# Replaced only with the reviewed restricted-PostgreSQL acceptance fingerprint.
PREPARATION_VISUAL_SHA256 = (
    "40bb34e9345e169fef0367fb495d4fd61bf757b970527d4a74733fdbdd089f78"
)
TABLE = PREPARATION_VISUAL_TABLE
FUNCTION = PREPARATION_VISUAL_FUNCTION
PREPARATION_VISUAL_SQL = _CATALOG_TEMPLATE.format(
    **CatalogLimits(2, 7, 14, 2, 2, 2)._asdict()
)


def preparation_visual_snapshot(connection: Connection) -> object:
    return connection.execute(
        text(PREPARATION_VISUAL_SQL),
        {
            "tables": [PREPARATION_VISUAL_TABLE],
            "functions": [PREPARATION_VISUAL_FUNCTION],
        },
    ).scalar_one()


def admit_preparation_visual_catalog(connection: Connection) -> None:
    if (
        catalog_fingerprint(preparation_visual_snapshot(connection))
        != PREPARATION_VISUAL_SHA256
    ):
        raise ValueError("Prepared artwork security catalog is incompatible.")


def has_preparation_visual_schema(engine: Engine) -> bool:
    with engine.connect() as connection:
        connection.exec_driver_sql("SET LOCAL statement_timeout = '2s'")
        present = connection.scalar(
            text(
                "SELECT to_regclass('gmi.prepared_identity_visual_claims') IS NOT NULL"
            )
        )
        if present is not True:
            return False
        admit_preparation_visual_catalog(connection)
        return True
