"""SC32 candidate product admission from exact SC31; no plan activation."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import competition_product_authority as reader
from game_market_intel.storage.postgresql import competition_product_deadline as timing
from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
from game_market_intel.storage.postgresql.competition_catalog import (
    admit_competition_catalog,
)
from game_market_intel.storage.postgresql.competition_collection_registration import (
    REGISTER_SIGNATURE,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.source_schedule_upgrade import body

CONTRACT = "gml-security-v32-competition-product"


def install_definitions(connection: Connection) -> None:
    """The caller must admit the exact predecessor and own an atomic transaction."""
    definitions = (
        timing.operation_body(
            body(
                connection, "daily_product_operation(uuid,uuid,text,text,uuid,boolean)"
            )
        ),
        timing.reap_body(body(connection, "reap_daily_products(uuid)")),
        timing.next_deadlines_body(body(connection, "next_model_recovery()")),
        timing.registration_body(body(connection, REGISTER_SIGNATURE)),
    )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    for definition in (timing.DEADLINE, timing.GUARD, reader.READ, *definitions):
        connection.execute(text(definition))
    for signature in (
        timing.DEADLINE_SIGNATURE,
        timing.GUARD_SIGNATURE,
        reader.SIGNATURE,
    ):
        connection.exec_driver_sql(
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC"
        )
    connection.exec_driver_sql(
        f"GRANT EXECUTE ON FUNCTION gmi.{reader.SIGNATURE} TO gmi_authenticated_runtime"
    )
    connection.exec_driver_sql(
        f"GRANT EXECUTE ON FUNCTION gmi.{timing.GUARD_SIGNATURE} TO gmi_schema_owner"
    )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(timing.TRIGGER)
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    connection.exec_driver_sql(
        f"REVOKE EXECUTE ON FUNCTION gmi.{timing.GUARD_SIGNATURE} FROM gmi_schema_owner"
    )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(
        "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner"
    )
    connection.exec_driver_sql("RESET ROLE")


def install(connection: Connection) -> None:
    """Fail before DDL on drift, enabled admission or active work."""
    admit_competition_catalog(connection)
    connection.execute(text("SET LOCAL lock_timeout='3s'"))
    connection.execute(text("SET LOCAL statement_timeout='10s'"))
    connection.execute(text("SET LOCAL ROLE gmi_auth_function_owner"))
    connection.execute(text("SELECT pg_advisory_xact_lock(18417,1)"))
    connection.execute(text("SELECT pg_advisory_xact_lock(18413,14)"))
    connection.execute(text(QUIESCENT))
    definitions = [
        replace_once(
            body(connection, signature),
            "gmi.security_contract_version()<>'gml-security-v31-competition'",
            f"gmi.security_contract_version()<>'{CONTRACT}'",
        )
        for signature in PASSWORD_HELPERS
    ]
    install_definitions(connection)
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    connection.execute(text("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner"))
    connection.execute(text("SET LOCAL ROLE gmi_auth_function_owner"))
    for definition in definitions:
        connection.execute(text(definition))
    connection.execute(
        text(
            "CREATE OR REPLACE FUNCTION gmi.security_contract_version() RETURNS text "
            "LANGUAGE sql IMMUTABLE PARALLEL SAFE SECURITY INVOKER "
            "SET search_path=pg_catalog AS $contract$ "
            f"SELECT '{CONTRACT}'::text $contract$;"
        )
    )
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    connection.execute(text("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner"))
