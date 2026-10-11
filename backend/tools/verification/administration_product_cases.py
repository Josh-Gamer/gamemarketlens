"""Final SC26 product allowance and owner notification HTTP integration.

Uses the real frozen catalog, ordinary transaction admission, and a separately
admitted web login. No component installer or catalog substitution is used.
The public policy is enabled only inside this disposable labelled task database.
"""

import json
from dataclasses import replace
from uuid import uuid4

from game_market_intel.storage.postgresql.administration_catalog import (
    REVISION,
    admit_administration_catalog,
)
from game_market_intel.storage.postgresql.administration_database import (
    admit_administration_database,
)
from game_market_intel.storage.postgresql.administration_principal import RUNTIME
from game_market_intel.storage.postgresql.session import (
    create_postgresql_session_factory,
)
from game_market_intel.storage.postgresql.session_families import (
    OperatorPostgresqlSessionFactory,
)
from tools.verification import administration_account_cases as accounts
from tools.verification import administration_allowance_cases as allowances
from tools.verification import administration_http_cases as http
from tools.verification import administration_identity_cases as identity
from tools.verification import postgresql_foundation as pg
from tools.verification.daily_product_pg import verify as bootstrap


def verify(resources, output):
    proofs, _ = bootstrap(resources, output / "predecessor", catalog_only=True)
    admin, runtime, url, roles, receiver, checker, owners = resources
    assert pg.is_task_database_name(url.database)
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    web = None
    try:
        suffix = uuid4().hex[:12]
        login, password = "gmi_web_" + suffix, "synthetic-web-" + suffix
        with admin.begin() as c:
            c.exec_driver_sql(
                f"CREATE ROLE {RUNTIME} NOLOGIN NOSUPERUSER NOCREATEDB "
                "NOCREATEROLE NOREPLICATION NOBYPASSRLS"
            )
            c.exec_driver_sql(
                f"CREATE ROLE {login} LOGIN PASSWORD '{password}' "
                "NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS"
            )
            c.exec_driver_sql(
                f"GRANT {RUNTIME} TO {login} WITH INHERIT TRUE,SET FALSE,ADMIN FALSE"
            )
        with migration.begin() as c:
            pg._run_alembic(c, "upgrade", REVISION)
        with runtime.authenticated_engine.connect() as c:
            admit_administration_catalog(c)
        elevated = identity.verify(resources, proofs)
        allowance_results = allowances.verify(
            resources, elevated, proofs[2], final_catalog=True
        )
        assert allowance_results["owned_allowance_final_catalog"]
        assert not allowance_results["owned_allowance_component_catalog_fixture"]

        web = pg.create_postgresql_engine(url.set(username=login, password=password))
        admit_administration_database(web)
        factories = replace(
            runtime.factories,
            operator=OperatorPostgresqlSessionFactory(
                create_postgresql_session_factory(web)
            ),
        )
        narrowed = replace(runtime, operator_engine=web, factories=factories)
        web_resources = (admin, narrowed, url, roles, receiver, checker, owners)
        account_results = accounts.verify(web_resources, elevated, proofs[2])
        http_results = http.verify(web_resources, elevated, proofs[2])
        admit_administration_database(web)
        with runtime.authenticated_engine.connect() as c:
            admit_administration_catalog(c)
        result = dict(
            **allowance_results,
            **account_results,
            **http_results,
            scope="final SC26 owner UoW and dedicated web allowance/notice HTTP",
            final_catalog_no_substitution=True,
            dedicated_pool_admission_before_and_after=True,
            public_policy_activated_only_in_isolated_database=True,
            production_sql=0,
            live_provider_calls=0,
        )
        (output / "administration-product-result.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps(result), flush=True)
    finally:
        if web is not None:
            web.dispose()
        migration.dispose()
