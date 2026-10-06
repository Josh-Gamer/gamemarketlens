"""Finite SC16 tables, function bodies and exact admission trigger definitions."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.model_execution_catalog import (
    model_execution_catalog_snapshot,
)
from game_market_intel.storage.postgresql.model_risk_schema import FUNCTIONS, TABLES
from game_market_intel.storage.postgresql.research_cost_catalog import (
    _CATALOG_TEMPLATE,
    CatalogLimits,
    catalog_fingerprint,
)

MODEL_RISK_SECURITY_CONTRACT = "gml-security-v16-model-risk"
MODEL_RISK_CATALOG_SHA256 = (
    "ac8a1f1821cba54647e54ea91b5c5a6aa127152567fff605f6e1474ea9b1eab9"
)
CATALOG_SQL = _CATALOG_TEMPLATE.format(**CatalogLimits(4, 21, 36, 5, 7, 5)._asdict())
TRIGGERS_SQL = """
SELECT coalesce(jsonb_agg(to_jsonb(t) ORDER BY relation,name),'[]'::jsonb)
FROM (
    SELECT c.relname AS relation,t.tgname AS name,t.tgenabled AS enabled,
        pg_get_triggerdef(t.oid) AS definition
    FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid
    JOIN pg_namespace n ON n.oid=c.relnamespace
    WHERE n.nspname='gmi' AND NOT t.tgisinternal
        AND c.relname IN ('research_cost_operations','report_translation_attempts',
            'strategy_attempts')
    ORDER BY c.relname,t.tgname LIMIT 4
) t
"""


def model_risk_catalog_snapshot(connection: Connection) -> object:
    return {
        "base": model_execution_catalog_snapshot(connection),
        "model_risk": connection.execute(
            text(CATALOG_SQL),
            {"tables": list(TABLES), "functions": list(FUNCTIONS)},
        ).scalar_one(),
        "triggers": connection.execute(text(TRIGGERS_SQL)).scalar_one(),
    }


def admit_model_risk_catalog(connection: Connection) -> None:
    if (
        not MODEL_RISK_CATALOG_SHA256
        or catalog_fingerprint(model_risk_catalog_snapshot(connection))
        != MODEL_RISK_CATALOG_SHA256
    ):
        raise ValueError("Model risk security catalog is incompatible.")
