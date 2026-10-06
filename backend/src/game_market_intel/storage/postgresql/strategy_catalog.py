"""Exact additive strategic catalog; admission remains closed until reviewed."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.report_language_catalog import (
    language_catalog_snapshot,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    _CATALOG_TEMPLATE,
    CatalogLimits,
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.strategy_schema import TABLES

STRATEGY_SECURITY_CONTRACT = "gml-security-v13-strategic-research"
# Reviewed isolated PostgreSQL 18.6 projection; no production learning.
STRATEGY_CATALOG_SHA256 = (
    "99542b08e556c91107afd6bcd81b28cb772be48c266304289e497cbe01ee0aa8"
)
FUNCTIONS = (
    "configure_strategy",
    "strategy_command",
    "read_strategy",
    "retire_strategy_bytes",
    "recover_strategy",
)
STRATEGY_CATALOG_SQL = _CATALOG_TEMPLATE.format(
    **CatalogLimits(6, 35, 72, 9, 10, 6)._asdict()
)
ALL_TRIGGERS_SQL = """
SELECT jsonb_agg(to_jsonb(x) ORDER BY table_name,trigger_name) FROM (
    SELECT c.relname AS table_name,t.tgname AS trigger_name,
        pg_get_triggerdef(t.oid) AS definition,t.tgenabled AS enabled
    FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid
    JOIN pg_namespace n ON n.oid=c.relnamespace
    WHERE n.nspname='gmi' AND NOT t.tgisinternal
    ORDER BY c.relname,t.tgname LIMIT 8
) x
"""


def strategy_catalog_snapshot(connection: Connection) -> object:
    base = language_catalog_snapshot(connection)
    if not isinstance(base, dict) or not isinstance(base["base"], dict):
        raise ValueError("Strategic predecessor projection is unavailable.")
    # Seven expected triggers plus an overflow sentinel; preserve old SC12 pin.
    base["base"]["all_triggers"] = connection.execute(
        text(ALL_TRIGGERS_SQL)
    ).scalar_one()
    return {
        "base": base,
        "strategy": connection.execute(
            text(STRATEGY_CATALOG_SQL),
            {"tables": [*TABLES, "strategy_recoveries"], "functions": list(FUNCTIONS)},
        ).scalar_one(),
    }


def admit_strategy_catalog(connection: Connection) -> None:
    if (
        not STRATEGY_CATALOG_SHA256
        or catalog_fingerprint(strategy_catalog_snapshot(connection))
        != STRATEGY_CATALOG_SHA256
    ):
        raise ValueError("Strategic security catalog is incompatible.")
