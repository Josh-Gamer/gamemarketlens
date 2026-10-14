"""Candidate continuing-policy successor; no authority rows or runtime writes."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import continuing_policy_rules as rules
from game_market_intel.storage.postgresql.automatic_candidate_append import (
    SIGNATURE as APPEND,
)
from game_market_intel.storage.postgresql.automatic_collection_registration import (
    SIGNATURE as REGISTER,
)
from game_market_intel.storage.postgresql.automatic_collection_schema import (
    AUTHORITY_SIGNATURE,
)
from game_market_intel.storage.postgresql.automatic_original_schema import (
    ALLOWED_SIGNATURE,
    REGISTER_SIGNATURE,
)
from game_market_intel.storage.postgresql.automatic_research_commands import (
    BIND_SIGNATURE,
)
from game_market_intel.storage.postgresql.continuing_policy_plan import PLAN, SIGNATURE
from game_market_intel.storage.postgresql.source_schedule_upgrade import body
from game_market_intel.storage.postgresql.uniform_research_authority import (
    VALIDATE_SIGNATURE,
)


def install_components(connection: Connection) -> None:
    """Caller admits the predecessor, custody components and atomic transaction."""
    definitions = (
        PLAN,
        rules.uniform_validator(body(connection, VALIDATE_SIGNATURE)),
        rules.bind_request(body(connection, BIND_SIGNATURE)),
        rules.collection_permission(body(connection, REGISTER), append=False),
        rules.collection_permission(body(connection, APPEND), append=True),
        rules.current_policy(
            body(connection, AUTHORITY_SIGNATURE), "statement_timestamp"
        ),
        rules.current_policy(body(connection, ALLOWED_SIGNATURE), "clock_timestamp"),
        rules.original_permission(body(connection, REGISTER_SIGNATURE)),
    )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    for definition in definitions:
        connection.execute(text(definition))
    connection.exec_driver_sql(f"REVOKE ALL ON FUNCTION gmi.{SIGNATURE} FROM PUBLIC")
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(
        "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner"
    )
    connection.exec_driver_sql("RESET ROLE")
