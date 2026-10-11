"""Independent SC27/SC28 startup, migration and complete metadata refusal."""

import asyncio
from uuid import uuid4

from sqlalchemy import text

from game_market_intel.storage.postgresql.account_restoration_catalog import (
    CONTRACT,
    REVISION,
    admit_restoration_catalog,
)
from game_market_intel.storage.postgresql.administration_database import (
    admit_administration_database,
)
from game_market_intel.storage.postgresql.administration_principal import RUNTIME
from game_market_intel.storage.postgresql.controlled_policy_catalog import (
    CONTRACT as PREDECESSOR,
)
from game_market_intel.storage.postgresql.controlled_policy_catalog import (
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
from tools.verification import account_restoration_business as business
from tools.verification import postgresql_foundation as pg
from tools.verification.administration_compatibility_cases import startup
from tools.verification.native_identity_pg import snapshot_data
from tools.verification.research_trial_profiles import verify as profiles


def drift(admin):
    changes = (
        "ALTER TABLE gmi.account_restoration_operations DISABLE ROW LEVEL SECURITY",
        "ALTER TABLE gmi.account_restoration_operations NO FORCE ROW LEVEL SECURITY",
        "ALTER TABLE gmi.account_restoration_operations ADD COLUMN drift text",
        "CREATE INDEX zz_drift ON gmi.account_restoration_operations(actor_sha256)",
        "GRANT SELECT ON gmi.account_restoration_operations TO gmi_operator_runtime",
        "GRANT UPDATE ON gmi.account_restoration_operations "
        "TO gmi_operator_function_owner",
        "GRANT EXECUTE ON FUNCTION gmi.restore_disabled_ordinary_account"
        "(uuid,uuid,uuid,timestamptz,text,text,timestamptz,timestamptz) "
        "TO gmi_administration_runtime",
        "ALTER FUNCTION gmi.restore_disabled_ordinary_account"
        "(uuid,uuid,uuid,timestamptz,text,text,timestamptz,timestamptz) "
        "SET search_path=public",
        "CREATE TABLE gmi.zz_drift(id integer)",
        "CREATE TYPE gmi.zz_drift AS ENUM('invalid')",
        "GRANT CREATE ON SCHEMA gmi TO gmi_operator_runtime",
    )
    for change in changes:
        with admin.connect() as c:
            tx = c.begin()
            c.execute(text(change))
            for consumer in (
                admit_restoration_catalog,
                admit_cost_catalog,
                admit_test_account_catalog,
                admit_product_execution_catalog,
            ):
                try:
                    consumer(c)
                except ValueError:
                    pass
                else:
                    raise AssertionError("Mutated restoration metadata was admitted.")
            tx.rollback()
            admit_restoration_catalog(c)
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
        profiles(resources, PREDECESSOR)
        asyncio.run(startup(resources, web_url, adopted=True, enabled=True))
        prepared = business.prepare(resources)
        before = snapshot_data(admin)
        with migration.connect() as c:
            tx = c.begin()
            pg._run_alembic(c, "upgrade", REVISION)
            admit_restoration_catalog(c)
            tx.rollback()
            admit_controlled_policy_catalog(c)
            assert (
                c.scalar(text("SELECT version_num FROM public.gmi_alembic_version"))
                == "r6cp0058"
            )
        assert snapshot_data(admin) == before
        with migration.begin() as c:
            pg._run_alembic(c, "upgrade", REVISION)
        after = snapshot_data(admin)
        assert {k: v for k, v in after.items() if k in before} == before
        assert after["account_restoration_operations"] == []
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
                admit_restoration_catalog(c)
        profiles(resources, CONTRACT)
        with runtime.authenticated_engine.connect() as c:
            admit_cost_catalog(c)
            admit_test_account_catalog(c)
            assert admit_product_execution_catalog(c) == CONTRACT
        admit_administration_database(web)
        asyncio.run(startup(resources, web_url, adopted=True, enabled=False))
        asyncio.run(startup(resources, web_url, adopted=True, enabled=True))
        result = business.verify(resources, web, migration, receiver, checker, prepared)
        result.update(
            migration_rollback_exact_sc27=True,
            predecessor_rows_preserved=True,
            installation_restores_nobody=True,
            exact_metadata_principals=8,
            sc27_and_sc28_application_startup=True,
            full_catalog_mutations_refused=drift(admin),
        )
        return result
    finally:
        web.dispose()
