"""Real SC47 consumer logins and private interface bounds; no activation."""

from collections.abc import Callable
from typing import Any, cast
from uuid import uuid4

from psycopg.rows import dict_row
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import DBAPIError

from game_market_intel.api.bff_application_database import (
    ApplicationLogin,
    admit_application_database,
)
from game_market_intel.storage.postgresql import create_postgresql_engine
from game_market_intel.storage.postgresql.account_disablement import _password_catalog
from game_market_intel.storage.postgresql.administration_database import (
    admit_administration_database,
)
from game_market_intel.storage.postgresql.administration_operator_catalog import (
    admit_operator_administration_catalog,
)
from game_market_intel.storage.postgresql.event_product_catalog import (
    CONTRACT,
    admit_event_catalog,
)
from game_market_intel.storage.postgresql.event_product_definitions import (
    FUNCTIONS,
    RUNTIME_SIGNATURES,
    TABLES,
)
from game_market_intel.storage.postgresql.model_capacity_catalog import (
    admit_product_job_catalog,
)
from game_market_intel.storage.postgresql.model_queue_budget_catalog import (
    admit_product_execution_catalog,
)
from game_market_intel.storage.postgresql.password_recovery_catalog import (
    admit_password_receiver,
)
from game_market_intel.storage.postgresql.password_revalidation_catalog import (
    admit_revalidation_principal,
)
from game_market_intel.storage.postgresql.visual_catalog import admit_visual_catalog
from tools.verification.native_identity_pg import snapshot_data


def verify(resources: tuple[Any, ...], *, contract: str = CONTRACT) -> list[str]:
    from game_market_intel.storage.postgresql.continuing_web_allowance_catalog import (
        CONTRACT as CONTINUING,
    )
    from game_market_intel.storage.postgresql.continuing_web_allowance_catalog import (
        admit_continuing_web_catalog,
    )

    assert contract in {CONTRACT, CONTINUING}
    continuing = contract == CONTINUING
    admit_catalog = admit_continuing_web_catalog if continuing else admit_event_catalog
    admin, runtime, url, _roles, receiver, checker, _owners = resources
    rows = cast(Callable[[Any], dict[str, Any]], snapshot_data)
    before = rows(admin)
    logins: tuple[tuple[ApplicationLogin, Engine], ...] = (
        ("authenticated", runtime.authenticated_engine),
        ("auth", runtime.auth_engine),
        ("pre_auth", runtime.pre_auth_engine),
    )
    for category, engine in logins:
        assert admit_application_database(engine, category) == contract
    admit_password_receiver(receiver)
    assert admit_revalidation_principal(checker) is True
    passed = [f"three BFF principals plus password receiver/checker admit {contract}"]

    raw = runtime.operator_engine.raw_connection()
    try:
        connection = raw.driver_connection
        original_factory = connection.row_factory
        connection.row_factory = dict_row
        try:
            connection.execute("SET TRANSACTION READ ONLY")
            admit_operator_administration_catalog(
                connection, official_events=not continuing, continuing_web=continuing
            )
            _password_catalog(connection, contract)
            try:
                admit_operator_administration_catalog(
                    connection,
                    official_events=not continuing,
                    continuing_web=continuing,
                    commercial_product=True,
                )
            except ValueError as error:
                assert "ambiguous" in str(error)
            else:
                raise AssertionError("Ambiguous operator profile admitted.")
        finally:
            connection.rollback()
            connection.row_factory = original_factory
    finally:
        raw.close()

    login = "gmi_event_admin_" + uuid4().hex[:12]
    password = "synthetic-event-administration"
    with admin.begin() as connection:
        connection.exec_driver_sql(
            f"CREATE ROLE {login} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
            f"NOREPLICATION NOBYPASSRLS PASSWORD '{password}'"
        )
        connection.exec_driver_sql(
            f"GRANT gmi_administration_runtime TO {login} "
            "WITH INHERIT TRUE,SET FALSE,ADMIN FALSE"
        )
    administration = create_postgresql_engine(
        url.set(username=login, password=password)
    )
    try:
        assert admit_administration_database(administration) == contract
    finally:
        administration.dispose()
    passed.append(f"operator and narrow management logins admit {contract}")

    with runtime.authenticated_engine.connect() as connection:
        assert admit_product_job_catalog(connection) == contract
        assert admit_product_execution_catalog(connection) == contract
        admit_visual_catalog(connection, durable=True)
        for signature, _definition in FUNCTIONS:
            allowed = connection.scalar(
                text("SELECT has_function_privilege(current_user,:f,'EXECUTE')"),
                {"f": "gmi." + signature},
            )
            assert allowed is (signature in RUNTIME_SIGNATURES), signature
        for table in TABLES:
            assert (
                connection.scalar(
                    text(
                        "SELECT has_table_privilege(current_user,:t,"
                        "'SELECT,INSERT,UPDATE,DELETE')"
                    ),
                    {"t": "gmi." + table},
                )
                is False
            ), table
        for signature in RUNTIME_SIGNATURES:
            name, types = signature[:-1].split("(")
            statement = (
                "SELECT gmi."
                + name
                + "("
                + ",".join("NULL::" + item for item in types.split(","))
                + ")"
            )
            try:
                with connection.begin_nested():
                    connection.execute(text(statement)).all()
            except DBAPIError as error:
                assert getattr(error.orig, "sqlstate", None) == "P0001", signature
            else:
                raise AssertionError("Unbound event entry admitted: " + signature)
    with admin.connect() as connection:
        admit_catalog(connection)
    assert rows(admin) == before
    passed.append(
        f"{len(FUNCTIONS)} event function ACLs, {len(TABLES)} private tables, "
        f"{len(RUNTIME_SIGNATURES)} unbound wrapper refusals; "
        "job/fee/artwork admission and unchanged business rows"
    )
    return passed
