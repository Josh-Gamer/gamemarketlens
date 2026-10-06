"""Deadline metadata only; no owner, report, image bytes or renewal authority."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.research_cost_catalog import (
    _CATALOG_TEMPLATE,
    CatalogLimits,
    catalog_fingerprint,
)

FUNCTION = "next_private_visual_expiry"
CATALOG_SHA256 = "c1050b8348ec44b860f0a3a43061470af8f54850a64e8f1a54dcc794debdecc0"
CATALOG_SQL = _CATALOG_TEMPLATE.format(**CatalogLimits(1, 1, 1, 1, 1, 2)._asdict())
DDL = """
CREATE FUNCTION gmi.next_private_visual_expiry()
RETURNS timestamptz LANGUAGE sql VOLATILE PARALLEL UNSAFE
SECURITY DEFINER SET search_path=pg_catalog,gmi,pg_temp AS $private_visual_schedule$
    SELECT min(CASE WHEN closed THEN clock_timestamp() ELSE display_ends_at END)
    FROM gmi.saved_report_visual_admissions
    WHERE configuration->>'use_basis'='private-research-visual-v1'
      AND (web_cache IS NOT NULL OR pdf_cache IS NOT NULL)
$private_visual_schedule$;
"""


def snapshot(connection: Connection) -> object:
    return connection.execute(
        text(CATALOG_SQL), {"tables": [], "functions": [FUNCTION]}
    ).scalar_one()


def admit(connection: Connection) -> None:
    if (
        not CATALOG_SHA256
        or catalog_fingerprint(snapshot(connection)) != CATALOG_SHA256
    ):
        raise ValueError("Private visual schedule catalog is incompatible.")
