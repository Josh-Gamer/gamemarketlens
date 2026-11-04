"""SC48 to SC49 delayed accounting; quiescent exact predecessor, no activation."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    official_web_wait_definitions as definitions,
)
from game_market_intel.storage.postgresql import official_web_wait_schema as schema
from game_market_intel.storage.postgresql import official_web_wait_source as source
from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
from game_market_intel.storage.postgresql.continuing_web_allowance_catalog import (
    CONTRACT as PREDECESSOR,
)
from game_market_intel.storage.postgresql.continuing_web_allowance_catalog import (
    admit_continuing_web_catalog,
)
from game_market_intel.storage.postgresql.event_product_transforms import (
    installed_successor,
)
from game_market_intel.storage.postgresql.model_capacity_upgrade import QUEUE_QUIESCENT
from game_market_intel.storage.postgresql.official_web_wait_catalog import CONTRACT
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.product_queue_upgrade import (
    PRODUCTS_QUIESCENT,
)
from game_market_intel.storage.postgresql.source_schedule_upgrade import body
from game_market_intel.storage.postgresql.strategy_timing_upgrade import BOUND_WORK

_OWNER = text(
    "SELECT pg_get_userbyid(p.proowner) FROM pg_proc p "
    "WHERE p.oid=to_regprocedure(:signature)"
)


def install(connection: Connection) -> None:
    """Caller owns commit; all original data and existing function ACLs survive."""
    admit_continuing_web_catalog(connection)
    connection.exec_driver_sql("SET LOCAL lock_timeout='3s'")
    connection.exec_driver_sql("SET LOCAL statement_timeout='10s'")
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    connection.exec_driver_sql("SELECT pg_advisory_xact_lock(18417,1)")
    connection.exec_driver_sql("SELECT pg_advisory_xact_lock(18413,14)")
    for gate in (QUIESCENT, BOUND_WORK, PRODUCTS_QUIESCENT, QUEUE_QUIESCENT):
        connection.execute(text(gate))
    replacements: list[tuple[str, str]] = []
    for signature, transform in definitions.TRANSFORMS.items():
        owner = connection.scalar(_OWNER, {"signature": "gmi." + signature})
        if owner not in {"gmi_schema_owner", "gmi_auth_function_owner"}:
            raise ValueError("Web wait predecessor owner differs: " + signature)
        replacements.append(
            (str(owner), installed_successor(body(connection, signature), transform))
        )
    helpers = [
        replace_once(
            body(connection, signature),
            f"gmi.security_contract_version()<>'{PREDECESSOR}'",
            f"gmi.security_contract_version()<>'{CONTRACT}'",
        )
        for signature in PASSWORD_HELPERS
    ]
    signatures = tuple(signature for signature, _ in definitions.FUNCTIONS)
    if (
        len(set(signatures)) != len(signatures)
        or set(signatures) & definitions.TRANSFORMS.keys()
    ):
        raise ValueError("Web wait function inventory overlaps.")
    if not set(definitions.RUNTIME_SIGNATURES) <= set(signatures) or set(
        definitions.RUNTIME_SIGNATURES
    ) & set(definitions.TRIGGER_SIGNATURES):
        raise ValueError("Web wait runtime inventory differs.")
    for signature in signatures:
        if connection.scalar(_OWNER, {"signature": "gmi." + signature}) is not None:
            raise ValueError("Web wait function already exists: " + signature)
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.execute(text(schema.DDL))
    connection.execute(text(source.DDL))
    for statement in schema.security_statements():
        if " ON FUNCTION " not in statement and not statement.startswith(
            "ALTER FUNCTION "
        ):
            connection.execute(text(statement))
    connection.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    for signature, definition in definitions.FUNCTIONS:
        connection.execute(text(definition))
        connection.exec_driver_sql(
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC"
        )
    for owner, definition in replacements:
        connection.exec_driver_sql(f"SET LOCAL ROLE {owner}")
        connection.execute(text(definition))
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    for definition in helpers:
        connection.execute(text(definition))
    for signature in definitions.TRIGGER_SIGNATURES:
        connection.exec_driver_sql(
            f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO gmi_schema_owner"
        )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.execute(text(schema.TRIGGERS))
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    for signature in definitions.TRIGGER_SIGNATURES:
        connection.exec_driver_sql(
            f"REVOKE EXECUTE ON FUNCTION gmi.{signature} FROM gmi_schema_owner"
        )
    for signature in definitions.RUNTIME_SIGNATURES:
        connection.exec_driver_sql(
            f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO gmi_authenticated_runtime"
        )
    connection.exec_driver_sql(
        "CREATE OR REPLACE FUNCTION gmi.security_contract_version() RETURNS text "
        "LANGUAGE sql IMMUTABLE PARALLEL SAFE SECURITY INVOKER "
        "SET search_path=pg_catalog AS $contract$ "
        f"SELECT '{CONTRACT}'::text $contract$;"
    )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(
        "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner"
    )
    connection.exec_driver_sql("RESET ROLE")
