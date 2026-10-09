"""SC22 to SC23 installation; predecessors are exact and history is retained."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import source_permit_bindings as permits
from game_market_intel.storage.postgresql import source_schedule_binding as binding
from game_market_intel.storage.postgresql import source_schedule_schema as schema
from game_market_intel.storage.postgresql import source_unknown_scope as unknowns
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

CONTRACT = "gml-security-v23-source-schedule"
FUNCTION_BODY = text(
    "SELECT pg_get_functiondef(p.oid) FROM pg_proc p "
    "JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='gmi' "
    "AND p.proname||'('||replace(oidvectortypes(p.proargtypes),', ', ',')||')'=:s"
)


def body(connection: Connection, signature: str) -> str:
    result = connection.scalar(FUNCTION_BODY, {"s": signature})
    if not isinstance(result, str):
        raise ValueError("Source schedule predecessor unavailable.")
    return result


def finalize(connection: Connection) -> None:
    """Advance only the marker-bound password helpers; no policy/data changes."""
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    connection.execute(text("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner"))
    connection.execute(text("SET LOCAL ROLE gmi_auth_function_owner"))
    for signature in (
        "adopt_password_revalidation(uuid,text,text,text,text,text,text,text,text,"
        "uuid[],integer,integer)",
        "expand_password_revalidation(uuid,uuid)",
        "adopt_password_absence(uuid)",
    ):
        connection.execute(
            text(
                replace_once(
                    body(connection, signature),
                    "gmi.security_contract_version()<>'gml-security-v22-queue-budget'",
                    f"gmi.security_contract_version()<>'{CONTRACT}'",
                )
            )
        )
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


def install(connection: Connection) -> None:
    definitions = (
        unknowns.discovery_body(
            permits.discovery_body(body(connection, permits.DISCOVERY_SIGNATURE))
        ),
        permits.joint_body(body(connection, permits.JOINT_SIGNATURE)),
        unknowns.joint_body(body(connection, unknowns.JOINT_SIGNATURE)),
    )
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    connection.execute(text(schema.DDL))
    for statement in schema.security_statements():
        connection.execute(text(statement))
    connection.execute(text("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner"))
    connection.execute(text("SET LOCAL ROLE gmi_auth_function_owner"))
    for definition in (
        binding.PARENT,
        binding.DISPATCH,
        binding.BOUND_COMMAND,
        unknowns.HELPER,
        *definitions,
    ):
        connection.execute(text(definition))
    for signature in (
        schema.SIGNATURE,
        binding.PARENT_SIGNATURE,
        binding.DISPATCH_SIGNATURE,
        unknowns.SIGNATURE,
    ):
        connection.execute(text(f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC"))
    connection.execute(
        text(
            f"GRANT EXECUTE ON FUNCTION gmi.{schema.SIGNATURE} "
            "TO gmi_authenticated_runtime"
        )
    )
    finalize(connection)
