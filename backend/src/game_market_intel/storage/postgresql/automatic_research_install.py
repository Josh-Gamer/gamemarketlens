"""Explicit candidate component installation, not a production migration.

A future frozen successor must call this only after predecessor admission and
quiescence checks. Component acceptance uses an isolated SC32 database. Existing
versions stay rejected by runtime composition until that successor is complete.
"""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import automatic_research_commands as commands
from game_market_intel.storage.postgresql import automatic_research_schema as schema
from game_market_intel.storage.postgresql import uniform_research_authority as authority
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.source_schedule_upgrade import body

_INTERNAL = (
    authority.STRATEGY_SIGNATURE,
    authority.VALIDATE_SIGNATURE,
    "validate_automatic_strategy(uuid,jsonb)",
    commands.SECONDS_SIGNATURE,
    commands.STATE_SIGNATURE,
    commands.ORIGINAL_SIGNATURE,
    "automatic_research_parent_guard()",
)
_RUNTIME = (authority.READ_SIGNATURE, commands.BIND_SIGNATURE, commands.READ_SIGNATURE)


def deadline_body(previous: str) -> str:
    return replace_once(
        previous,
        "    IF budget IS NULL OR budget='null'::jsonb",
        """    IF budget->>'version'='automatic-product-v1' THEN
        IF p_state->>'kind' IS DISTINCT FROM 'report'
        THEN RAISE EXCEPTION 'Automatic product kind unavailable.'; END IF;
        RETURN created+make_interval(secs=>gmi.automatic_product_seconds(budget));
    END IF;
    IF budget IS NULL OR budget='null'::jsonb""",
    )


def budget_guard_body(previous: str) -> str:
    return replace_once(
        previous,
        "    IF budget='null'::jsonb THEN RETURN NEW; END IF;",
        """    IF budget='null'::jsonb THEN RETURN NEW; END IF;
    IF budget->>'version'='automatic-product-v1' THEN
        PERFORM gmi.validate_automatic_product_state(NEW.state);
        RETURN NEW;
    END IF;""",
    )


def install_components(connection: Connection) -> None:
    """Caller owns predecessor verification, isolated scope and atomic rollback."""
    validator = authority.strategy_validator(
        body(connection, "configure_strategy(uuid,jsonb,boolean)")
    )
    deadline = deadline_body(body(connection, "daily_product_deadline(jsonb)"))
    guard = budget_guard_body(body(connection, "competition_product_budget_guard()"))
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(schema.DDL)
    for statement in schema.security_statements():
        connection.exec_driver_sql(statement)
    connection.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    for definition in (
        validator,
        authority.STRATEGY,
        authority.VALIDATE,
        authority.CONFIGURE,
        authority.READ,
        commands.SECONDS,
        commands.BIND,
        commands.STATE,
        commands.READ,
        commands.ORIGINAL,
        schema.PARENT_GUARD,
        deadline,
        guard,
    ):
        connection.execute(text(definition))
    for signature in (*_INTERNAL, *_RUNTIME, authority.CONFIGURE_SIGNATURE):
        connection.exec_driver_sql(
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC"
        )
    for signature in _RUNTIME:
        connection.exec_driver_sql(
            f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO gmi_authenticated_runtime"
        )
    connection.exec_driver_sql(
        f"GRANT EXECUTE ON FUNCTION gmi.{authority.CONFIGURE_SIGNATURE} "
        "TO gmi_operator_runtime"
    )
    trigger = "automatic_research_parent_guard()"
    connection.exec_driver_sql(
        f"GRANT EXECUTE ON FUNCTION gmi.{trigger} TO gmi_schema_owner"
    )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(schema.TRIGGER)
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    connection.exec_driver_sql(
        f"REVOKE EXECUTE ON FUNCTION gmi.{trigger} FROM gmi_schema_owner"
    )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(
        "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner"
    )
    connection.exec_driver_sql("RESET ROLE")
