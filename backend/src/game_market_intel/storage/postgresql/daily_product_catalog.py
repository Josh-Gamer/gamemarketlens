"""Exact SC21 daily-product catalog; never learn a fingerprint at runtime.

The complete trigger projection preserves every inherited guard and fails closed
on drift. Adopting the schema does not configure or activate a public quota.
"""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.automatic_recovery_catalog import (
    automatic_recovery_snapshot,
)
from game_market_intel.storage.postgresql.daily_product_operation_schema import (
    TABLE as OPERATION_TABLE,
)
from game_market_intel.storage.postgresql.daily_product_policy_schema import TABLE
from game_market_intel.storage.postgresql.daily_product_schema import (
    TABLES as JOURNAL_TABLES,
)
from game_market_intel.storage.postgresql.model_abandonment_schema import (
    TABLE as ABANDONMENT_TABLE,
)
from game_market_intel.storage.postgresql.private_visual_schedule import admit
from game_market_intel.storage.postgresql.research_cost_catalog import (
    _CATALOG_TEMPLATE,
    CatalogLimits,
    catalog_fingerprint,
)

TABLES = (*JOURNAL_TABLES, TABLE, ABANDONMENT_TABLE, OPERATION_TABLE)
FUNCTIONS = (
    "daily_product_attempt_immutable",
    "configure_daily_product_policy",
    "abandon_model_request",
    "reap_daily_products",
    "maintain_owned_daily_products",
    "reconcile_daily_product",
    "synchronize_closed_daily_product",
    "daily_product_operation",
    "daily_product_operations_fenced",
    "lock_daily_product_execution",
)
DAILY_PRODUCT_CONTRACT = "gml-security-v21-daily-product"
# Frozen after reviewing the isolated PostgreSQL projection, never at startup.
DAILY_PRODUCT_SHA256 = (
    "b85b58b30659e294f47834a757ba1e056dc819f618df8446ca07d9dd7c73cb31"
)
CATALOG_SQL = _CATALOG_TEMPLATE.format(**CatalogLimits(9, 40, 99, 13, 24, 11)._asdict())
TRIGGERS_SQL = """
SELECT jsonb_agg(to_jsonb(t) ORDER BY table_name,trigger_name) FROM (
    SELECT c.relname AS table_name,t.tgname AS trigger_name,t.tgenabled,
        pg_get_triggerdef(t.oid) AS definition
    FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid
    JOIN pg_namespace n ON n.oid=c.relnamespace
    WHERE n.nspname='gmi' AND NOT t.tgisinternal
    ORDER BY c.relname,t.tgname LIMIT 15
) t
"""


def daily_product_snapshot(connection: Connection) -> object:
    return {
        "base": automatic_recovery_snapshot(connection),
        "daily_product": connection.execute(
            text(CATALOG_SQL),
            {"tables": list(TABLES), "functions": list(FUNCTIONS)},
        ).scalar_one(),
        "all_triggers": connection.execute(text(TRIGGERS_SQL)).scalar_one(),
    }


def admit_daily_product_catalog(connection: Connection) -> None:
    if (
        not DAILY_PRODUCT_SHA256
        or catalog_fingerprint(daily_product_snapshot(connection))
        != DAILY_PRODUCT_SHA256
    ):
        raise ValueError("Daily product catalog is incompatible.")
    admit(connection)
