"""Real SC47–SC49 consumer logins and private interface bounds; no activation."""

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
    from game_market_intel.storage.postgresql import (
        commercial_regeneration_catalog as regeneration,
    )
    from game_market_intel.storage.postgresql import event_semantic_catalog as semantic
    from game_market_intel.storage.postgresql import model_followup_catalog as followup
    from game_market_intel.storage.postgresql import news_recovery_catalog as recovery
    from game_market_intel.storage.postgresql import official_web_wait_catalog as wait
    from game_market_intel.storage.postgresql import (
        official_web_wait_definitions as definitions,
    )
    from game_market_intel.storage.postgresql import password_probe_catalog as probe
    from game_market_intel.storage.postgresql import root_wait_catalog as root_wait
    from game_market_intel.storage.postgresql import (
        saved_read_lock_catalog as saved_read,
    )
    from game_market_intel.storage.postgresql import (
        strategic_wait_catalog as strategic,
    )
    from game_market_intel.storage.postgresql import (
        wait_verification_catalog as refresh,
    )
    from game_market_intel.storage.postgresql.continuing_web_allowance_catalog import (
        CONTRACT as CONTINUING,
    )
    from game_market_intel.storage.postgresql.continuing_web_allowance_catalog import (
        admit_continuing_web_catalog,
    )
    from game_market_intel.storage.postgresql.official_web_wait_schema import (
        TABLES as WAIT_TABLES,
    )

    assert contract in {
        CONTRACT,
        CONTINUING,
        wait.CONTRACT,
        refresh.CONTRACT,
        recovery.CONTRACT,
        strategic.CONTRACT,
        semantic.CONTRACT,
        regeneration.CONTRACT,
        root_wait.CONTRACT,
        probe.CONTRACT,
        saved_read.CONTRACT,
        followup.CONTRACT,
    }
    continuing = contract == CONTINUING
    waiting = contract in {
        wait.CONTRACT,
        refresh.CONTRACT,
        recovery.CONTRACT,
        strategic.CONTRACT,
        semantic.CONTRACT,
        regeneration.CONTRACT,
        root_wait.CONTRACT,
        probe.CONTRACT,
        saved_read.CONTRACT,
        followup.CONTRACT,
    }
    admit_catalog = {
        CONTRACT: admit_event_catalog,
        CONTINUING: admit_continuing_web_catalog,
        wait.CONTRACT: wait.admit_web_wait_catalog,
        refresh.CONTRACT: refresh.admit_wait_verification_catalog,
        recovery.CONTRACT: recovery.admit_news_recovery_catalog,
        strategic.CONTRACT: strategic.admit_strategic_wait_catalog,
        semantic.CONTRACT: semantic.admit_event_semantic_catalog,
        regeneration.CONTRACT: regeneration.admit_commercial_regeneration_catalog,
        root_wait.CONTRACT: root_wait.admit_root_wait_catalog,
        probe.CONTRACT: probe.admit_password_probe_catalog,
        saved_read.CONTRACT: saved_read.admit_saved_read_catalog,
        followup.CONTRACT: followup.admit_followup_catalog,
    }[contract]
    functions = FUNCTIONS + (definitions.FUNCTIONS if waiting else ())
    tables = TABLES + (WAIT_TABLES if waiting else ())
    signatures = RUNTIME_SIGNATURES + (
        definitions.RUNTIME_SIGNATURES if waiting else ()
    )
    flags = dict(
        official_events=contract == CONTRACT,
        continuing_web=continuing,
        web_wait=contract == wait.CONTRACT,
        wait_verification=contract == refresh.CONTRACT,
        news_recovery=contract == recovery.CONTRACT,
        strategic_wait=contract == strategic.CONTRACT,
        event_semantics=contract == semantic.CONTRACT,
        commercial_regeneration=contract == regeneration.CONTRACT,
        root_wait=contract == root_wait.CONTRACT,
        password_probe=contract == probe.CONTRACT,
        saved_read_locks=contract == saved_read.CONTRACT,
        model_followup=contract == followup.CONTRACT,
    )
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
            admit_operator_administration_catalog(connection, **flags)
            _password_catalog(connection, contract)
            try:
                admit_operator_administration_catalog(
                    connection,
                    **flags,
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
        for signature, _definition in functions:
            allowed = connection.scalar(
                text("SELECT has_function_privilege(current_user,:f,'EXECUTE')"),
                {"f": "gmi." + signature},
            )
            assert allowed is (signature in signatures), signature
        for table in tables:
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
        for signature in signatures:
            if signature in {
                "reconcile_official_web_accounting_waits()",
                "next_official_web_accounting_lookup()",
            }:
                value = connection.scalar(text("SELECT gmi." + signature))
                if signature == "reconcile_official_web_accounting_waits()":
                    assert type(value) is int and value == 0
                else:
                    assert value is None
                continue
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
        f"{len(functions)} event/wait function ACLs, {len(tables)} private tables, "
        f"{len(signatures)} runtime interface bounds; "
        "job/fee/artwork admission and unchanged business rows"
    )
    return passed
