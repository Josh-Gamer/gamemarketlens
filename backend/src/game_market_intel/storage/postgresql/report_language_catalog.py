"""Exact language-revision catalog; no hash is learned from production."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.report_translation_catalog import (
    FUNCTIONS as TRANSLATION_FUNCTIONS,
)
from game_market_intel.storage.postgresql.report_translation_catalog import (
    translation_catalog_snapshot,
)
from game_market_intel.storage.postgresql.report_translation_schema import TABLES
from game_market_intel.storage.postgresql.research_cost_catalog import (
    _CATALOG_TEMPLATE,
    CatalogLimits,
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.test_account_catalog import (
    test_account_catalog_snapshot,
)

LANGUAGE_SECURITY_CONTRACT = "gml-security-v11-language-versions"
# Reviewed PostgreSQL 18.6: preserved tables/RLS, eight translation indexes,
# three owner-bound functions and unchanged legacy translation definitions.
LANGUAGE_CATALOG_SHA256 = (
    "29e4528b542823ed396a4fd7f71d261ec3d23380a712b64a0138be72fc3205f0"
)
FUNCTIONS = (
    "report_translation_version_command",
    "read_report_translation_version",
    "list_report_translation_revisions",
)
LANGUAGE_CATALOG_SQL = _CATALOG_TEMPLATE.format(
    **CatalogLimits(1, 1, 1, 1, 1, 4)._asdict()
)
LANGUAGE_TRANSLATION_SQL = _CATALOG_TEMPLATE.format(
    **CatalogLimits(5, 31, 66, 9, 9, 6)._asdict()
)


def language_catalog_snapshot(connection: Connection) -> object:
    base = translation_catalog_snapshot(connection)
    if not isinstance(base, dict):
        raise ValueError("Translation catalog projection is unavailable.")
    # Eight expected indexes plus one overflow sentinel; keep the SC9/10 pin frozen.
    base["translation"] = connection.execute(
        text(LANGUAGE_TRANSLATION_SQL),
        {"tables": list(TABLES), "functions": list(TRANSLATION_FUNCTIONS)},
    ).scalar_one()
    return {
        "base": base,
        "product_policy": test_account_catalog_snapshot(connection),
        "language_versions": connection.execute(
            text(LANGUAGE_CATALOG_SQL),
            {"tables": [], "functions": list(FUNCTIONS)},
        ).scalar_one(),
    }


def admit_language_catalog(connection: Connection) -> None:
    if (
        not LANGUAGE_CATALOG_SHA256
        or catalog_fingerprint(language_catalog_snapshot(connection))
        != LANGUAGE_CATALOG_SHA256
    ):
        raise ValueError("Language-version security catalog is incompatible.")
