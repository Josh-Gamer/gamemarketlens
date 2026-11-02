"""Actual restricted SC46 consumer admissions; no activation or provider calls."""

from uuid import uuid4

from psycopg.rows import dict_row
from sqlalchemy import text

from game_market_intel.api.bff_application_database import admit_application_database
from game_market_intel.storage.postgresql.account_disablement import _password_catalog
from game_market_intel.storage.postgresql.administration_database import (
    admit_administration_database,
)
from game_market_intel.storage.postgresql.administration_operator_catalog import (
    admit_operator_administration_catalog,
)
from game_market_intel.storage.postgresql.commercial_product_catalog import (
    CONTRACT,
    admit_commercial_catalog,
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
from tools.verification import postgresql_foundation as pg
from tools.verification.native_identity_pg import snapshot_data


def verify(resources):
    admin, runtime, url, _roles, receiver, checker, _owners = resources
    before = snapshot_data(admin)
    for category, engine in (
        ("authenticated", runtime.authenticated_engine),
        ("auth", runtime.auth_engine),
        ("pre_auth", runtime.pre_auth_engine),
    ):
        assert admit_application_database(engine, category) == CONTRACT
    admit_password_receiver(receiver)
    assert admit_revalidation_principal(checker) is True
    passed = ["three BFF principals and both password principals admit exact SC46"]

    raw = runtime.operator_engine.raw_connection()
    try:
        connection = raw.driver_connection
        original_factory = connection.row_factory
        connection.row_factory = dict_row
        try:
            connection.execute("SET TRANSACTION READ ONLY")
            admit_operator_administration_catalog(connection, commercial_product=True)
            _password_catalog(connection, CONTRACT)
            try:
                admit_operator_administration_catalog(
                    connection, commercial_product=True, news_product=True
                )
            except ValueError:
                pass
            else:
                raise AssertionError("Ambiguous operator profile admitted.")
        finally:
            connection.rollback()
            connection.row_factory = original_factory
    finally:
        raw.close()

    # A distinct task-only login verifies the existing web-management membership.
    login = "gmi_commercial_admin_" + uuid4().hex[:12]
    password = "synthetic-commercial-administration"
    with admin.begin() as connection:
        connection.exec_driver_sql(
            f"CREATE ROLE {login} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
            f"NOREPLICATION NOBYPASSRLS PASSWORD '{password}'"
        )
        connection.exec_driver_sql(
            f"GRANT gmi_administration_runtime TO {login} "
            "WITH INHERIT TRUE,SET FALSE,ADMIN FALSE"
        )
    administration = pg.create_postgresql_engine(
        url.set(username=login, password=password)
    )
    try:
        assert admit_administration_database(administration) == CONTRACT
    finally:
        administration.dispose()
    passed.append("operator and narrow web-management principals admit exact SC46")

    with runtime.authenticated_engine.connect() as connection:
        assert admit_product_job_catalog(connection) == CONTRACT
        assert admit_product_execution_catalog(connection) == CONTRACT
        admit_visual_catalog(connection, durable=True)
        assert not connection.scalar(
            text(
                "SELECT has_function_privilege(current_user,"
                "'gmi.model_execution_item(uuid,text,uuid)','EXECUTE')"
            )
        )
    with admin.connect() as connection:
        admit_commercial_catalog(connection)
    from tools.verification.language_routing_postgresql import verify as languages

    passed.extend(languages(admin))
    from tools.verification.strategy_capacity_postgresql import verify as capacity

    passed.extend(capacity(admin))
    assert snapshot_data(admin) == before
    passed.append("job/fee/artwork admissions preserve all data and execution privacy")
    return passed
