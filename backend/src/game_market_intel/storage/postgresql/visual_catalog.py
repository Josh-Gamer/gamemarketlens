"""Independent additive visual catalog; no research/security catalog changes."""

from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine

from game_market_intel.storage.postgresql.research_cost_catalog import (
    _CATALOG_TEMPLATE,
    CatalogLimits,
    catalog_fingerprint,
)

VISUAL_TABLE = "saved_report_visual_admissions"
VISUAL_FUNCTIONS = frozenset(
    {
        "configure_saved_report_visual",
        "saved_report_visual_command",
    }
)
VISUAL_CATALOG_SHA256 = (
    "948ad132b9032f7c4331e00ce453171f11de7599cddf8507dd9053c9d2369c22"
)
VISUAL_SQL = _CATALOG_TEMPLATE.format(**CatalogLimits(2, 9, 25, 3, 2, 3)._asdict())


def visual_catalog_snapshot(connection: Connection) -> object:
    return connection.execute(
        text(VISUAL_SQL),
        {
            "tables": [VISUAL_TABLE],
            "functions": sorted(VISUAL_FUNCTIONS),
        },
    ).scalar_one()


def admit_visual_catalog(connection: Connection) -> None:
    digest = catalog_fingerprint(visual_catalog_snapshot(connection))
    if digest != VISUAL_CATALOG_SHA256:
        raise ValueError("Saved visual catalog unavailable.")


def require_visual_schema(engine: Engine) -> None:
    with engine.connect() as connection:
        connection.execute(text("SET TRANSACTION READ ONLY"))
        connection.execute(text("SET LOCAL statement_timeout = '5s'"))
        admit_visual_catalog(connection)
