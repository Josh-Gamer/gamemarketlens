"""Explicit forward-only admission retry upgrade; no app startup mutations.

Keep every closed admission and claim. Only a new operator adoption can create
another attempt, and at most one unclosed admission may exist per owner/report.
No existing permission, row, research ledger or Alembic revision is changed.
"""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.visual_catalog import (
    admit_visual_catalog,
    visual_catalog_snapshot,
)

LEGACY_VISUAL_SHA256 = (
    "45f82d311e2368f57d24967f83efcf27eb47eb3bd085254c7f5b20bef66076f7"
)
UPGRADE = """
ALTER TABLE gmi.saved_report_visual_admissions DROP CONSTRAINT
    saved_report_visual_admissions_owner_user_id_report_id_key;
CREATE UNIQUE INDEX saved_visual_one_active_owner_report
    ON gmi.saved_report_visual_admissions(owner_user_id,report_id) WHERE NOT closed;
"""


def upgrade_visual_retry_schema(connection: Connection) -> None:
    """Caller owns the transaction; exact legacy catalog and all-closed required."""
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql("SET LOCAL statement_timeout = '5s'")
    connection.exec_driver_sql("SET LOCAL lock_timeout = '1s'")
    if connection.execute(
        text("SELECT version_num FROM public.gmi_alembic_version")
    ).scalars().all() != ["r5na0027"]:
        raise ValueError("Visual retry requires the exact base revision.")
    connection.exec_driver_sql(
        "LOCK TABLE gmi.saved_report_visual_admissions IN ACCESS EXCLUSIVE MODE"
    )
    if catalog_fingerprint(visual_catalog_snapshot(connection)) != LEGACY_VISUAL_SHA256:
        raise ValueError("Visual retry requires the exact legacy catalog.")
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    if connection.scalar(
        text(
            "SELECT EXISTS(SELECT 1 FROM gmi.saved_report_visual_admissions "
            "WHERE NOT closed)"
        )
    ):
        raise ValueError("Close every prior visual admission before upgrading.")
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(UPGRADE)
    admit_visual_catalog(connection)
