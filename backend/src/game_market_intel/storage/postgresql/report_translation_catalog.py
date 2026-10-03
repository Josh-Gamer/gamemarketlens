"""Exact translation schema projection; no learned production admission."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.discovery_recovery_catalog import (
    recovery_catalog_snapshot,
)
from game_market_intel.storage.postgresql.report_translation_schema import TABLES
from game_market_intel.storage.postgresql.research_cost_catalog import (
    _CATALOG_TEMPLATE,
    CatalogLimits,
    catalog_fingerprint,
)

TRANSLATION_SECURITY_CONTRACT = "gml-security-v9-report-translation"
# Reviewed PostgreSQL 18.6 projection, including all five non-internal triggers.
TRANSLATION_CATALOG_SHA256 = (
    "fe315258f57620769d47fddad5bd76119e851359730b36b0b59d081b7171ca15"
)
FUNCTIONS = (
    "configure_report_translation",
    "report_translation_command",
    "read_report_translation",
    "retire_report_translation_bytes",
    "recover_report_translation",
)
TRANSLATION_CATALOG_SQL = _CATALOG_TEMPLATE.format(
    **CatalogLimits(5, 31, 66, 8, 9, 6)._asdict()
)
TRIGGERS_SQL = """
SELECT jsonb_agg(to_jsonb(x) ORDER BY table_name,trigger_name) FROM (
    SELECT c.relname AS table_name,t.tgname AS trigger_name,
        pg_get_triggerdef(t.oid) AS definition,t.tgenabled AS enabled
    FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid
    JOIN pg_namespace n ON n.oid=c.relnamespace
    WHERE n.nspname='gmi'
      AND t.tgname IN ('report_translation_retired','report_translation_owner_deleted')
    ORDER BY c.relname,t.tgname LIMIT 3
) x
"""
ALL_TRIGGERS_SQL = """
SELECT jsonb_agg(to_jsonb(x) ORDER BY table_name,trigger_name) FROM (
    SELECT c.relname AS table_name,t.tgname AS trigger_name,
        pg_get_triggerdef(t.oid) AS definition,t.tgenabled AS enabled
    FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid
    JOIN pg_namespace n ON n.oid=c.relnamespace
    WHERE n.nspname='gmi' AND NOT t.tgisinternal
    ORDER BY c.relname,t.tgname LIMIT 6
) x
"""


def translation_catalog_snapshot(connection: Connection) -> object:
    return {
        "base": recovery_catalog_snapshot(connection),
        "translation": connection.execute(
            text(TRANSLATION_CATALOG_SQL),
            {"tables": list(TABLES), "functions": list(FUNCTIONS)},
        ).scalar_one(),
        "retention_triggers": connection.execute(text(TRIGGERS_SQL)).scalar_one(),
        "all_triggers": connection.execute(text(ALL_TRIGGERS_SQL)).scalar_one(),
    }


def admit_translation_catalog(connection: Connection) -> None:
    if (
        catalog_fingerprint(translation_catalog_snapshot(connection))
        != TRANSLATION_CATALOG_SHA256
    ):
        raise ValueError("Saved translation security catalog is incompatible.")
