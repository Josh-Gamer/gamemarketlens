"""Independent SC26/27 migration, compatibility and complete drift acceptance."""

import asyncio
from uuid import uuid4

from sqlalchemy import text

from game_market_intel.storage.postgresql.administration_catalog import (
    admit_administration_catalog,
)
from game_market_intel.storage.postgresql.administration_database import (
    admit_administration_database,
)
from game_market_intel.storage.postgresql.administration_principal import RUNTIME
from game_market_intel.storage.postgresql.controlled_policy_catalog import (
    CONTRACT,
    REVISION,
    admit_controlled_policy_catalog,
)
from game_market_intel.storage.postgresql.model_queue_budget_catalog import (
    admit_product_execution_catalog,
)
from game_market_intel.storage.postgresql.research_cost_catalog import (
    admit_cost_catalog,
)
from game_market_intel.storage.postgresql.test_account_catalog import (
    admit_test_account_catalog,
)
from tools.verification import controlled_policy_cases as cases
from tools.verification import postgresql_foundation as pg
from tools.verification.administration_compatibility_cases import startup
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.research_trial_profiles import verify as profiles


def drift(admin):
    changes = (
        "ALTER TABLE gmi.controlled_policy_changes DISABLE ROW LEVEL SECURITY",
        "ALTER TABLE gmi.controlled_policy_changes NO FORCE ROW LEVEL SECURITY",
        "ALTER TABLE gmi.controlled_policy_changes ADD COLUMN drift text",
        "CREATE INDEX zz_drift ON gmi.controlled_policy_changes(actor_sha256)",
        "GRANT SELECT ON gmi.controlled_policy_changes TO gmi_authenticated_runtime",
        "GRANT UPDATE ON gmi.controlled_policy_changes TO gmi_operator_runtime",
        "GRANT EXECUTE ON FUNCTION gmi.configure_controlled_policies"
        "(uuid,integer,text,boolean,boolean,boolean,text) "
        "TO gmi_administration_runtime",
        "GRANT EXECUTE ON FUNCTION gmi.configure_daily_product_policy"
        "(uuid,text,jsonb,text) TO gmi_operator_runtime",
        "ALTER FUNCTION gmi.read_controlled_policy_state() SET search_path=public",
        "CREATE FUNCTION gmi.zz_drift() RETURNS boolean LANGUAGE sql AS 'SELECT true'",
        "CREATE TABLE gmi.zz_drift(id integer)",
        "CREATE TYPE gmi.zz_drift AS ENUM('invalid')",
        "GRANT CREATE ON SCHEMA gmi TO gmi_operator_runtime",
    )
    for change in changes:
        with admin.connect() as c:
            tx = c.begin()
            c.execute(text(change))
            for consumer in (
                admit_controlled_policy_catalog,
                admit_cost_catalog,
                admit_test_account_catalog,
                admit_product_execution_catalog,
            ):
                try:
                    consumer(c)
                except ValueError:
                    pass
                else:
                    raise AssertionError("Mutated successor metadata was admitted.")
            tx.rollback()
            admit_controlled_policy_catalog(c)
    return len(changes)


def verify(resources, migration):
    admin, runtime, url, _, receiver, checker, _ = resources
    suffix = uuid4().hex[:12]
    login, password = "gmi_web_" + suffix, "synthetic-web-" + suffix
    web_url = url.set(username=login, password=password)
    with admin.begin() as c:
        c.exec_driver_sql(
            f"CREATE ROLE {login} LOGIN PASSWORD '{password}' "
            "NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS"
        )
        c.exec_driver_sql(
            f"GRANT {RUNTIME} TO {login} WITH INHERIT TRUE,SET FALSE,ADMIN FALSE"
        )
    web = pg.create_postgresql_engine(web_url)
    try:
        profiles(resources, "gml-security-v26-administration")
        asyncio.run(startup(resources, web_url, adopted=True, enabled=True))
        before = snapshot_data(admin)
        with migration.connect() as c:
            tx = c.begin()
            pg._run_alembic(c, "upgrade", REVISION)
            admit_controlled_policy_catalog(c)
            tx.rollback()
            admit_administration_catalog(c)
            assert (
                c.scalar(text("SELECT version_num FROM public.gmi_alembic_version"))
                == "r6am0057"
            )
        assert snapshot_data(admin) == before
        with migration.begin() as c:
            pg._run_alembic(c, "upgrade", REVISION)
        after = snapshot_data(admin)
        assert {k: v for k, v in after.items() if k in before} == before
        assert after["controlled_policy_control"] == [dict(singleton=1, revision=0)]
        assert after["controlled_policy_changes"] == []
        for engine in (
            migration,
            runtime.auth_engine,
            runtime.authenticated_engine,
            runtime.pre_auth_engine,
            runtime.operator_engine,
            receiver,
            checker,
            web,
        ):
            with engine.connect() as c:
                admit_controlled_policy_catalog(c)
        profiles(resources, CONTRACT)
        with runtime.authenticated_engine.connect() as c:
            admit_cost_catalog(c)
            admit_test_account_catalog(c)
            assert admit_product_execution_catalog(c) == CONTRACT
        admit_administration_database(web)
        asyncio.run(startup(resources, web_url, adopted=True, enabled=False))
        asyncio.run(startup(resources, web_url, adopted=True, enabled=True))
        result = cases.verify(resources)
        for command in (cases.READ, cases.APPLY):
            cases.refused(
                web,
                command,
                cases.parameters(cases.state(runtime.operator_engine)),
                code="42501",
                prefix="permission denied",
            )
        admit_administration_database(web)
        result.update(
            migration_rollback_exact_sc26=True,
            predecessor_rows_preserved=True,
            migration_does_not_activate=True,
            exact_metadata_principals=8,
            sc26_and_sc27_application_startup=True,
            dedicated_administration_cannot_configure=True,
            full_catalog_mutations_refused=drift(admin),
        )
        return result
    finally:
        web.dispose()
