"""SC31 candidate installation from exact SC30; no policy or plan activation."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    competition_collection_authority as authority,
)
from game_market_intel.storage.postgresql import (
    competition_collection_publication as publication,
)
from game_market_intel.storage.postgresql import (
    competition_collection_registration as registration,
)
from game_market_intel.storage.postgresql import competition_collection_rules as rules
from game_market_intel.storage.postgresql import competition_collection_store as store
from game_market_intel.storage.postgresql import competition_model_commands as model
from game_market_intel.storage.postgresql import competition_saved_read as reader
from game_market_intel.storage.postgresql import competition_source_schedule as schedule
from game_market_intel.storage.postgresql import source_schedule_binding as binding
from game_market_intel.storage.postgresql import source_schedule_schema as queue
from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
from game_market_intel.storage.postgresql.daily_product_completion_catalog import (
    admit_completion_catalog,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.source_schedule_upgrade import body

CONTRACT = "gml-security-v31-competition"
TABLES = (*store.TABLES, *registration.TABLES, *publication.TABLES)


def install_sources(connection: Connection) -> None:
    """Explicit component installer, also used by pre-migration synthetic checks."""
    parent = schedule.parent_body(body(connection, binding.PARENT_SIGNATURE))
    command = schedule.command_body(body(connection, queue.SIGNATURE))
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    for definition in (store.DDL, registration.DDL, publication.DDL):
        connection.exec_driver_sql(definition)
    for statement in (
        *store.security_statements(),
        *registration.security_statements(),
        *publication.security_statements(),
    ):
        connection.exec_driver_sql(statement)
    connection.exec_driver_sql(schedule.STEP_CONSTRAINT)
    connection.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    for definition in (
        *rules.FUNCTIONS,
        authority.VALIDATE,
        registration.CONFIGURE,
        store.COMMAND,
        registration.REGISTER,
        publication.PUBLISH,
        publication.READ,
        publication.RETIRE,
        parent,
        command,
    ):
        connection.execute(text(definition))
    for signature in (
        *rules.SIGNATURES,
        store.SIGNATURE,
        "validate_competition_plan(jsonb)",
        registration.CONFIGURE_SIGNATURE,
        registration.REGISTER_SIGNATURE,
        publication.PUBLISH_SIGNATURE,
        publication.READ_SIGNATURE,
        "retire_competition_collection_bytes()",
    ):
        connection.exec_driver_sql(
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC"
        )
    for signature in (
        store.SIGNATURE,
        registration.REGISTER_SIGNATURE,
        publication.PUBLISH_SIGNATURE,
        publication.READ_SIGNATURE,
    ):
        connection.exec_driver_sql(
            f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO gmi_authenticated_runtime"
        )
    connection.exec_driver_sql(
        f"GRANT EXECUTE ON FUNCTION gmi.{registration.CONFIGURE_SIGNATURE} "
        "TO gmi_operator_runtime"
    )
    connection.exec_driver_sql(
        "GRANT EXECUTE ON FUNCTION gmi.retire_competition_collection_bytes() "
        "TO gmi_schema_owner"
    )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(publication.TRIGGERS)
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    connection.exec_driver_sql(
        "REVOKE EXECUTE ON FUNCTION gmi.retire_competition_collection_bytes() "
        "FROM gmi_schema_owner"
    )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(
        "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner"
    )
    connection.exec_driver_sql("RESET ROLE")


def install_models(connection: Connection, predecessor: str) -> None:
    """Preserve the existing strategic command ACL and fee/queue ownership."""
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    connection.execute(text(model.GUARD))
    connection.exec_driver_sql(
        f"REVOKE ALL ON FUNCTION gmi.{model.GUARD_SIGNATURE} FROM PUBLIC"
    )
    connection.execute(text(model.command_body(predecessor)))
    connection.execute(text(reader.READ))
    connection.exec_driver_sql(
        f"REVOKE ALL ON FUNCTION gmi.{reader.SIGNATURE} FROM PUBLIC"
    )
    connection.exec_driver_sql(
        f"GRANT EXECUTE ON FUNCTION gmi.{reader.SIGNATURE} TO gmi_authenticated_runtime"
    )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(
        "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner"
    )
    connection.exec_driver_sql("RESET ROLE")


def install(connection: Connection) -> None:
    """Caller owns atomic commit; reject drift and active work before mutation."""
    admit_completion_catalog(connection)
    connection.execute(text("SET LOCAL lock_timeout='3s'"))
    connection.execute(text("SET LOCAL statement_timeout='10s'"))
    connection.execute(text("SET LOCAL ROLE gmi_auth_function_owner"))
    connection.execute(text("SELECT pg_advisory_xact_lock(18417,1)"))
    connection.execute(text("SELECT pg_advisory_xact_lock(18413,14)"))
    connection.execute(text(QUIESCENT))
    definitions = [
        replace_once(
            body(connection, signature),
            "gmi.security_contract_version()<>'gml-security-v30-bound-completion'",
            f"gmi.security_contract_version()<>'{CONTRACT}'",
        )
        for signature in PASSWORD_HELPERS
    ]
    predecessor = body(connection, model.COMMAND_SIGNATURE)
    install_sources(connection)
    install_models(connection, predecessor)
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
