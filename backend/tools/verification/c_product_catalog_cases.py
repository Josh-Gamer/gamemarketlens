"""Native SC43 installer/admission faults; predecessor rows survive rollback."""

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.storage.postgresql.durable_artwork_catalog import (
    admit_artwork_catalog,
)
from game_market_intel.storage.postgresql.news_product_catalog import (
    CONTRACT,
    NEWS_COMPACT_SHA256,
    NEWS_SHA256,
    admit_news_catalog,
    news_snapshot,
)
from game_market_intel.storage.postgresql.news_product_upgrade import install
from game_market_intel.storage.postgresql.news_runtime_interfaces import INTERFACES
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from tools.verification.c_runtime_interface_cases import TABLES
from tools.verification.product_jobs_pg import function_inventory

QUEUE = (
    "UPDATE gmi.product_queue_control SET maximum_nonterminal=20,"
    "maximum_progress=6,accepted_per_minute=10,accepted_per_owner_minute=1,"
    "wait_seconds=1800,lease_seconds=45,recovery_batch=20,"
)


def verify(engine):
    passed = []
    with engine.connect() as c:
        admit_artwork_catalog(c)
        original = function_inventory(c)
        c.rollback()
        for action in (
            "UPDATE gmi.research_cost_control SET enabled=true WHERE singleton=1",
            QUEUE + "accepting=true,claiming=false WHERE singleton=1",
            QUEUE + "accepting=false,claiming=true WHERE singleton=1",
        ):
            tx = c.begin()
            try:
                c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
                assert c.execute(text(action)).rowcount == 1
                c.exec_driver_sql("RESET ROLE")
                try:
                    install(c)
                except DBAPIError as error:
                    assert error.orig.sqlstate == "P0001"
                    assert "Close and drain" in str(error.orig)
                else:
                    raise AssertionError("Enabled work accepted by C migration")
            finally:
                tx.rollback()
            admit_artwork_catalog(c)
            assert function_inventory(c) == original
            c.rollback()
        passed.append("enabled research, accepting queue and claiming queue rejected")
        with c.begin():
            with c.begin_nested() as fault:
                c.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
                c.exec_driver_sql(
                    "ALTER FUNCTION gmi.security_contract_version() "
                    "SET search_path=pg_catalog,gmi"
                )
                try:
                    install(c)
                except ValueError as error:
                    assert "incompatible" in str(error)
                else:
                    raise AssertionError("Drifted predecessor accepted")
                assert (
                    c.scalar(text("SELECT to_regclass('gmi.news_collection_runs')"))
                    is None
                )
                fault.rollback()
        passed.append("changed predecessor rejected before new tables")
        tx = c.begin()
        try:
            install(c)
            assert c.scalar(text("SELECT gmi.security_contract_version()")) == CONTRACT
            full = news_snapshot(c)
            compact = news_snapshot(c, compact=True)
            assert catalog_fingerprint(full) == NEWS_SHA256
            assert catalog_fingerprint(compact) == NEWS_COMPACT_SHA256
            for role in (
                "gmi_authenticated_runtime",
                "gmi_operator_runtime",
                "gmi_auth_runtime",
                "gmi_preauth_runtime",
            ):
                for table in TABLES:
                    for privilege in ("SELECT", "INSERT", "UPDATE", "DELETE"):
                        assert (
                            c.scalar(
                                text(
                                    "SELECT has_table_privilege("
                                    ":role,:table,:privilege)"
                                ),
                                dict(
                                    role=role, table="gmi." + table, privilege=privilege
                                ),
                            )
                            is False
                        )
            assert (
                c.scalar(
                    text(
                        "SELECT has_schema_privilege("
                        "'gmi_auth_function_owner','gmi','CREATE')"
                    )
                )
                is False
            )
            passed.append(
                "full and compact exact SC43 fingerprints; no runtime table grants "
                "or leftover schema CREATE"
            )
            for role in ("gmi_authenticated_runtime", "gmi_auth_runtime"):
                c.exec_driver_sql(f"SET LOCAL ROLE {role}")
                admit_news_catalog(c)
            c.exec_driver_sql("RESET ROLE")
            passed.append("authenticated and authentication roles read exact catalog")
            faults = (
                (
                    "gmi_schema_owner",
                    "ALTER TABLE gmi.news_collection_runs DISABLE ROW LEVEL SECURITY",
                ),
                (
                    "gmi_schema_owner",
                    "GRANT SELECT ON gmi.news_collection_runs "
                    "TO gmi_authenticated_runtime",
                ),
                (
                    "gmi_auth_function_owner",
                    f"ALTER FUNCTION gmi.{INTERFACES[0]} SET search_path=pg_catalog",
                ),
                (
                    "gmi_auth_function_owner",
                    f"REVOKE EXECUTE ON FUNCTION gmi.{INTERFACES[0]} "
                    "FROM gmi_authenticated_runtime",
                ),
                (
                    "gmi_schema_owner",
                    "CREATE FUNCTION gmi.c_catalog_injected() RETURNS integer "
                    "LANGUAGE sql AS 'SELECT 1'",
                ),
                (
                    "gmi_schema_owner",
                    "ALTER TABLE gmi.news_collection_runs ADD COLUMN injected boolean",
                ),
                (
                    "gmi_schema_owner",
                    "ALTER TABLE gmi.news_model_operations DISABLE TRIGGER USER",
                ),
            )
            for role, statement in faults:
                with c.begin_nested() as fault:
                    c.exec_driver_sql(f"SET LOCAL ROLE {role}")
                    c.exec_driver_sql(statement)
                    try:
                        admit_news_catalog(c)
                    except ValueError:
                        pass
                    else:
                        raise AssertionError("Changed C catalog accepted")
                    fault.rollback()
                admit_news_catalog(c)
            passed.append(
                "seven catalog mutations rejected: RLS, table ACL, search path, "
                "function ACL, added function/column and disabled triggers"
            )
        finally:
            tx.rollback()
        admit_artwork_catalog(c)
        assert function_inventory(c) == original
        passed.append("exact SC42 catalog and functions restored by rollback")
    return dict(
        passed=passed,
        full_sha256=NEWS_SHA256,
        compact_sha256=NEWS_COMPACT_SHA256,
        source_or_model_calls=0,
        production_adoption=False,
        fixture_scope="isolated migration-role switch; no committed Alembic upgrade",
    )
