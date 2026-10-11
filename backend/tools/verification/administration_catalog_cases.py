"""Final SC25/SC26 migration, complete metadata drift and transaction proof.

Fresh synthetic database only. This does not activate administration, public
parameters, manual provider checks, application pools or production permissions.
"""

import json

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.storage.postgresql import (
    administration_allowance_schema,
    administration_grant_schema,
    administration_identity_schema,
    administration_incident_schema,
    administration_recovery_schema,
    public_product_risk_schema,
    saved_image_read_catalog,
)
from game_market_intel.storage.postgresql.administration_catalog import (
    ADMINISTRATION_SHA256,
    CONTRACT,
    REVISION,
    administration_snapshot,
    admit_administration_catalog,
)
from game_market_intel.storage.postgresql.administration_principal import RUNTIME
from game_market_intel.storage.postgresql.research_cost_catalog import (
    catalog_fingerprint,
)
from game_market_intel.storage.postgresql.session_idle60_catalog import (
    admit_session_idle60_catalog,
)
from tools.verification import administration_saved_image_cases
from tools.verification import postgresql_foundation as pg
from tools.verification.daily_product_pg import verify as bootstrap
from tools.verification.native_identity_pg import snapshot_data

TABLES = (
    *administration_identity_schema.TABLES,
    administration_grant_schema.TABLE,
    *administration_allowance_schema.TABLES,
    *administration_incident_schema.TABLES,
    *administration_recovery_schema.TABLES,
    public_product_risk_schema.TABLE,
)


def refuses_catalog(connection):
    try:
        admit_administration_catalog(connection)
    except ValueError:
        return
    raise AssertionError("Changed or predecessor catalog was admitted.")


def migration_refusal(migration, expected):
    try:
        with migration.begin() as c:
            pg._run_alembic(c, "upgrade", REVISION)
    except Exception as error:
        current = error
        while current is not None:
            if isinstance(current, expected):
                if isinstance(current, DBAPIError):
                    assert current.orig.sqlstate == "P0001"
                    assert str(current.orig).startswith(
                        "Close and drain before administration migration."
                    )
                else:
                    assert (
                        str(current) == "Administration database principal is invalid."
                    )
                return
            current = current.__cause__ or current.__context__
        raise
    raise AssertionError("Unsafe migration was accepted.")


def drift(admin):
    changes = (
        "ALTER TABLE gmi.administration_grants DISABLE ROW LEVEL SECURITY",
        "ALTER TABLE gmi.administration_grants NO FORCE ROW LEVEL SECURITY",
        "ALTER TABLE gmi.administration_grants ADD COLUMN drift integer",
        "ALTER TABLE gmi.administration_grants ADD CONSTRAINT zz_drift CHECK(true)",
        "CREATE INDEX zz_drift ON gmi.administration_grants(user_id)",
        "CREATE POLICY zz_drift ON gmi.administration_grants "
        "FOR SELECT TO gmi_operator_runtime USING(true)",
        "ALTER TABLE gmi.model_recovery_jobs DISABLE TRIGGER "
        "administration_recovery_incident",
        "GRANT SELECT(user_id) ON gmi.users TO gmi_administration_runtime",
        "GRANT EXECUTE ON FUNCTION gmi.read_administration_access(uuid,uuid) "
        "TO gmi_authenticated_runtime",
        "ALTER FUNCTION gmi.administration_identity(uuid) SET search_path=public",
        "CREATE FUNCTION gmi.zz_drift() RETURNS boolean LANGUAGE sql AS 'SELECT true'",
        "CREATE TABLE gmi.zz_drift(id integer)",
        "CREATE TYPE gmi.zz_drift AS ENUM('invalid')",
        "GRANT CREATE ON SCHEMA gmi TO gmi_administration_runtime",
        f"DROP FUNCTION gmi.{saved_image_read_catalog.SIGNATURE}",
        f"ALTER FUNCTION gmi.{saved_image_read_catalog.SIGNATURE} "
        "SET search_path=public",
    )
    for change in changes:
        with admin.connect() as c:
            transaction = c.begin()
            c.execute(text("SET LOCAL statement_timeout='10s'"))
            c.execute(text("SET LOCAL lock_timeout='3s'"))
            c.execute(text(change))
            refuses_catalog(c)
            transaction.rollback()
            admit_administration_catalog(c)
    return len(changes)


def capture(resources, output):
    """Preparation only: installer metadata, never migration-gate acceptance."""
    from game_market_intel.storage.postgresql.administration_upgrade import install

    bootstrap(resources, output / "predecessor", catalog_only=True)
    admin, _, url, roles, *_ = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with admin.begin() as c:
            c.execute(
                text(
                    f"CREATE ROLE {RUNTIME} NOLOGIN NOSUPERUSER NOCREATEDB "
                    "NOCREATEROLE NOREPLICATION NOBYPASSRLS"
                )
            )
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r5si0056")
        with migration.begin() as c:
            install(c)
        with admin.connect() as c:
            snapshot = administration_snapshot(c)
        result = dict(
            scope="isolated catalog preparation; NOT acceptance",
            fingerprint=catalog_fingerprint(snapshot),
            snapshot=snapshot,
        )
        (output / "administration-capture.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8"
        )
        print(
            json.dumps(dict(scope=result["scope"], fingerprint=result["fingerprint"])),
            flush=True,
        )
    finally:
        migration.dispose()


def verify(resources, output):
    bootstrap(resources, output / "predecessor", catalog_only=True)
    admin, runtime, url, roles, receiver, checker, _ = resources
    migration = pg.create_postgresql_engine(
        pg._role_specific_url(url, pg._principal(roles, "migration"))
    )
    try:
        with migration.connect() as c:
            pg._run_alembic(c, "upgrade", "r5si0056")
            admit_session_idle60_catalog(c)
            refuses_catalog(c)
        before = snapshot_data(admin)
        migration_refusal(migration, ValueError)
        assert snapshot_data(admin) == before
        with admin.begin() as c:
            c.execute(
                text(
                    f"CREATE ROLE {RUNTIME} NOLOGIN NOSUPERUSER NOCREATEDB "
                    "NOCREATEROLE NOREPLICATION NOBYPASSRLS"
                )
            )
        for enabled, active in ((True, 0), (False, 1)):
            with admin.begin() as c:
                c.execute(
                    text(
                        "INSERT INTO gmi.research_cost_control"
                        "(singleton,policy,enabled,limit_units,max_active,"
                        "active_count) "
                        "VALUES(1,'{}',:enabled,1000000,2,:active)"
                    ),
                    dict(enabled=enabled, active=active),
                )
            opened = snapshot_data(admin)
            migration_refusal(migration, DBAPIError)
            assert snapshot_data(admin) == opened
            with admin.begin() as c:
                c.execute(text("DELETE FROM gmi.research_cost_control"))
        assert snapshot_data(admin) == before
        with migration.connect() as c:
            transaction = c.begin()
            pg._run_alembic(c, "upgrade", REVISION)
            admit_administration_catalog(c)
            transaction.rollback()
            admit_session_idle60_catalog(c)
            assert (
                c.scalar(text("SELECT version_num FROM public.gmi_alembic_version"))
                == "r5si0056"
            )
        assert snapshot_data(admin) == before
        with migration.connect() as c:
            c.execute(text("SET LOCAL ROLE gmi_schema_owner"))
            assert (
                c.scalar(
                    text(
                        "SELECT to_regprocedure(:signature)",
                    ),
                    dict(signature="gmi." + saved_image_read_catalog.SIGNATURE),
                )
                is None
            )
        image_drifts = administration_saved_image_cases.verify(migration)
        assert snapshot_data(admin) == before
        with migration.begin() as c:
            pg._run_alembic(c, "upgrade", REVISION)
            saved_image_read_catalog.admit(c)
        after = snapshot_data(admin)
        assert set(after) - set(before) == set(TABLES)
        assert {key: value for key, value in after.items() if key in before} == before
        assert all(
            after[name] == []
            for name in TABLES
            if name != "administration_recovery_control"
        )
        with admin.connect() as c:
            assert c.scalar(text("SELECT gmi.security_contract_version()")) == CONTRACT
            assert (
                c.scalar(text("SELECT version_num FROM public.gmi_alembic_version"))
                == REVISION
            )
            assert c.execute(
                text(
                    "SELECT singleton,enabled,version "
                    "FROM gmi.administration_recovery_control"
                )
            ).all() == [(1, False, "manual-response-review-v1")]
            catalog = administration_snapshot(c)
        for engine in (
            migration,
            runtime.operator_engine,
            runtime.auth_engine,
            runtime.pre_auth_engine,
            runtime.authenticated_engine,
            receiver,
            checker,
        ):
            with engine.connect() as c:
                admit_administration_catalog(c)
        result = dict(
            scope="SC26 migration/catalog only; application/UI adoption pending",
            catalog_sha256=catalog_fingerprint(catalog),
            expected_sha256=ADMINISTRATION_SHA256,
            missing_runtime_role_refused=True,
            open_or_active_admission_refused=True,
            exact_predecessor_rollback=True,
            absent_image_installation_rolled_back=True,
            adopted_image_preserved=True,
            adopted_image_mutations_refused=image_drifts,
            predecessor_data_preserved=True,
            empty_grants_and_disabled_manual_policy=True,
            metadata_readback_principals=7,
            catalog_mutations_rejected=drift(admin),
            production_sql=0,
            live_provider_calls=0,
        )
        assert result["catalog_sha256"] == result["expected_sha256"]
        (output / "administration-catalog.json").write_text(
            json.dumps(catalog, sort_keys=True, indent=2) + "\n", encoding="utf-8"
        )
        (output / "administration-catalog-result.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps(result), flush=True)
    finally:
        migration.dispose()
