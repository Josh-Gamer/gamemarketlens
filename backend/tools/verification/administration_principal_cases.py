"""Native function-only principal proof, using only a fresh labelled task cluster."""

from contextlib import contextmanager
from dataclasses import replace
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from game_market_intel.storage.postgresql.administration_principal import (
    RUNTIME,
    admit_administration_principal,
)
from game_market_intel.storage.postgresql.administration_web_upgrade import install
from game_market_intel.storage.postgresql.session import (
    create_postgresql_session_factory,
)
from game_market_intel.storage.postgresql.session_families import (
    OperatorPostgresqlSessionFactory,
)
from tools.verification import postgresql_foundation as pg


def admitted(engine, *, expected=True):
    with engine.connect() as c:
        c.execute(text("SET TRANSACTION READ ONLY"))
        c.execute(text("SET LOCAL statement_timeout='5s'"))
        try:
            admit_administration_principal(c)
        except ValueError as error:
            assert not expected, "The narrow principal was refused."
            assert str(error) == "Administration database principal is invalid."
        else:
            assert expected, "An excessive or incomplete principal was admitted."


def changed(admin, engine, label, change, restore):
    with admin.begin() as c:
        c.exec_driver_sql(change)
    try:
        admitted(engine, expected=False)
    except BaseException as error:
        raise AssertionError("Principal fault not safely refused: " + label) from error
    finally:
        with admin.begin() as c:
            c.exec_driver_sql(restore)
    admitted(engine)


def faults(admin, engine, login):
    cases = []
    for attribute in (
        "SUPERUSER",
        "CREATEDB",
        "CREATEROLE",
        "REPLICATION",
        "BYPASSRLS",
    ):
        cases.append(
            (
                "login-" + attribute.lower(),
                f"ALTER ROLE {login} {attribute}",
                f"ALTER ROLE {login} NO{attribute}",
            )
        )
    cases += [
        (
            "capability-login",
            f"ALTER ROLE {RUNTIME} LOGIN",
            f"ALTER ROLE {RUNTIME} NOLOGIN",
        ),
        (
            "capability-bypass",
            f"ALTER ROLE {RUNTIME} BYPASSRLS",
            f"ALTER ROLE {RUNTIME} NOBYPASSRLS",
        ),
        (
            "additional-login-membership",
            f"GRANT gmi_operator_runtime TO {login}",
            f"REVOKE gmi_operator_runtime FROM {login}",
        ),
        (
            "capability-inherits-operator",
            f"GRANT gmi_operator_runtime TO {RUNTIME}",
            f"REVOKE gmi_operator_runtime FROM {RUNTIME}",
        ),
        (
            "set-role-option",
            f"GRANT {RUNTIME} TO {login} WITH SET TRUE",
            f"GRANT {RUNTIME} TO {login} WITH SET FALSE",
        ),
        (
            "admin-option",
            f"GRANT {RUNTIME} TO {login} WITH ADMIN TRUE",
            f"GRANT {RUNTIME} TO {login} WITH ADMIN FALSE",
        ),
        (
            "no-inherit-option",
            f"GRANT {RUNTIME} TO {login} WITH INHERIT FALSE",
            f"GRANT {RUNTIME} TO {login} WITH INHERIT TRUE",
        ),
        (
            "direct-column-read",
            f"GRANT SELECT(user_id) ON gmi.users TO {login}",
            f"REVOKE SELECT(user_id) ON gmi.users FROM {login}",
        ),
        (
            "capability-table-write",
            f"GRANT UPDATE ON gmi.users TO {RUNTIME}",
            f"REVOKE UPDATE ON gmi.users FROM {RUNTIME}",
        ),
        (
            "gmi-ddl",
            f"GRANT CREATE ON SCHEMA gmi TO {login}",
            f"REVOKE CREATE ON SCHEMA gmi FROM {login}",
        ),
        (
            "public-ddl",
            f"GRANT CREATE ON SCHEMA public TO {login}",
            f"REVOKE CREATE ON SCHEMA public FROM {login}",
        ),
        (
            "schema-grant-option",
            f"GRANT USAGE ON SCHEMA gmi TO {login} WITH GRANT OPTION",
            f"REVOKE USAGE ON SCHEMA gmi FROM {login}",
        ),
        (
            "missing-executable",
            "REVOKE EXECUTE ON FUNCTION gmi.read_administration_access(uuid,uuid) "
            f"FROM {RUNTIME}",
            "GRANT EXECUTE ON FUNCTION gmi.read_administration_access(uuid,uuid) "
            f"TO {RUNTIME}",
        ),
        (
            "executable-grant-option",
            "GRANT EXECUTE ON FUNCTION gmi.read_administration_access(uuid,uuid) "
            f"TO {login} WITH GRANT OPTION",
            "REVOKE EXECUTE ON FUNCTION gmi.read_administration_access(uuid,uuid) "
            f"FROM {login}",
        ),
        (
            "internal-executable",
            f"GRANT EXECUTE ON FUNCTION gmi.administration_identity(uuid) TO {login}",
            "REVOKE EXECUTE ON FUNCTION gmi.administration_identity(uuid) "
            f"FROM {login}",
        ),
        (
            "foreign-schema-executable",
            "CREATE FUNCTION public.web_principal_fault() RETURNS int "
            "LANGUAGE sql AS 'SELECT 1'",
            "DROP FUNCTION public.web_principal_fault()",
        ),
        (
            "readable-view",
            "CREATE VIEW public.web_principal_fault AS SELECT user_id FROM gmi.users; "
            f"GRANT SELECT ON public.web_principal_fault TO {login}",
            "DROP VIEW public.web_principal_fault",
        ),
        (
            "sequence-privilege",
            "CREATE SEQUENCE public.web_principal_fault; "
            f"GRANT USAGE ON SEQUENCE public.web_principal_fault TO {login}",
            "DROP SEQUENCE public.web_principal_fault",
        ),
    ]
    for label, change, restore in cases:
        changed(admin, engine, label, change, restore)
    return len(cases)


def refused_sql(engine):
    denied = 0
    for command in (
        "SELECT user_id FROM gmi.users LIMIT 0",
        "SELECT * FROM gmi.daily_product_attempts LIMIT 0",
        "SELECT * FROM gmi.administration_grants LIMIT 0",
        "UPDATE gmi.users SET role=role WHERE false",
        "SELECT gmi.administration_identity(NULL)",
        "SELECT gmi.configure_password_security(NULL,NULL,NULL,NULL,true)",
        "SET ROLE gmi_operator_runtime",
        f"SET ROLE {RUNTIME}",
    ):
        with engine.connect() as c:
            try:
                c.exec_driver_sql(command)
            except DBAPIError as error:
                assert error.orig.sqlstate == "42501", error.orig.sqlstate
                denied += 1
            else:
                raise AssertionError("Web principal obtained non-web authority.")
    return denied


@contextmanager
def web_resources(resources, migration):
    admin, runtime, url, roles, receiver, checker, owners = resources
    assert pg.is_task_database_name(url.database)
    suffix = uuid4().hex[:12]
    login, password = "gmi_web_" + suffix, "synthetic-web-" + suffix
    with admin.begin() as c:
        c.exec_driver_sql(
            f"CREATE ROLE {RUNTIME} NOLOGIN NOSUPERUSER NOCREATEDB "
            "NOCREATEROLE NOREPLICATION NOBYPASSRLS"
        )
        c.exec_driver_sql(
            f"CREATE ROLE {login} LOGIN NOSUPERUSER NOCREATEDB "
            "NOCREATEROLE NOREPLICATION NOBYPASSRLS "
            f"PASSWORD '{password}'"
        )
        c.exec_driver_sql(
            f"GRANT {RUNTIME} TO {login} WITH INHERIT TRUE, SET FALSE, ADMIN FALSE"
        )
    engine = pg.create_postgresql_engine(url.set(username=login, password=password))
    try:
        admitted(engine, expected=False)
        with migration.connect() as c:
            tx = c.begin()
            install(c)
            tx.rollback()
        admitted(engine, expected=False)
        with migration.begin() as c:
            install(c)
        admitted(engine)
        rejected = faults(admin, engine, login)
        denied = refused_sql(engine)
        for other in (
            runtime.operator_engine,
            runtime.authenticated_engine,
            runtime.pre_auth_engine,
            runtime.auth_engine,
            receiver,
            checker,
            migration,
            admin,
        ):
            admitted(other, expected=False)
        factories = replace(
            runtime.factories,
            operator=OperatorPostgresqlSessionFactory(
                create_postgresql_session_factory(engine)
            ),
        )
        narrowed = replace(runtime, operator_engine=engine, factories=factories)
        yield (
            (admin, narrowed, url, roles, receiver, checker, owners),
            dict(
                web_principal_faults_rejected=rejected,
                web_principal_non_web_sql_denied=denied,
                web_principal_other_families_rejected=8,
                web_principal_grant_rollback=True,
                web_principal_function_only=True,
            ),
        )
    finally:
        engine.dispose()
