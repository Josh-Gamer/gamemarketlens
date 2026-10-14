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
        "saved_report_visual_cache",
        "expire_saved_report_visual_cache",
        "delete_saved_report_visual_cache",
    }
)
VISUAL_AUTHENTICATED_FUNCTIONS = VISUAL_FUNCTIONS - {"configure_saved_report_visual"}
LEGACY_VISUAL_CATALOG_SHA256 = (
    "45f82d311e2368f57d24967f83efcf27eb47eb3bd085254c7f5b20bef66076f7"
)
VISUAL_CATALOG_SHA256 = (
    "948ad132b9032f7c4331e00ce453171f11de7599cddf8507dd9053c9d2369c22"
)
DURABLE_VISUAL_CATALOG_SHA256 = (
    "2354ec8e95c6ed3525e588d64dfb87a19698657d95e52826ea72c7d44e83f664"
)
REPORT_BOUND_VISUAL_CATALOG_SHA256 = (
    "c569cccdca25254592252e4052c3f736c004cf40ef3f7bbeae9526605927885b"
)
VISUAL_SQL = _CATALOG_TEMPLATE.format(**CatalogLimits(2, 12, 28, 3, 2, 6)._asdict())


def visual_catalog_snapshot(connection: Connection) -> object:
    return connection.execute(
        text(VISUAL_SQL),
        {
            "tables": [VISUAL_TABLE],
            "functions": sorted(VISUAL_FUNCTIONS),
        },
    ).scalar_one()


def admit_visual_catalog(
    connection: Connection,
    *,
    application_inventory: bool = False,
    durable: bool = False,
) -> None:
    digest = catalog_fingerprint(visual_catalog_snapshot(connection))
    accepted = {DURABLE_VISUAL_CATALOG_SHA256, REPORT_BOUND_VISUAL_CATALOG_SHA256}
    if not durable:
        accepted.add(VISUAL_CATALOG_SHA256)
    if application_inventory:
        # Closed startup can span the explicit upgrade. Image-resource admission
        # still requires the current catalog through the strict default below.
        accepted.add(LEGACY_VISUAL_CATALOG_SHA256)
    if digest not in accepted:
        raise ValueError("Saved visual catalog unavailable.")


def require_visual_schema(engine: Engine, *, durable: bool = False) -> None:
    with engine.connect() as connection:
        connection.execute(text("SET TRANSACTION READ ONLY"))
        connection.execute(text("SET LOCAL statement_timeout = '5s'"))
        admit_visual_catalog(connection, durable=durable)
