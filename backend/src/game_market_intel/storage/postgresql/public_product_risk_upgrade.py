"""Install the personal-risk component during a controlled successor migration.

The caller owns predecessor admission, closed/drained execution, transaction and
final catalog marker. This component neither adopts daily limits nor commits.
"""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import public_product_risk_schema as schema
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.source_schedule_upgrade import body


def install(connection: Connection) -> None:
    availability = replace_once(
        body(connection, "model_risk_availability(uuid,bigint)"),
        schema.PRIOR_PREDICATE,
        schema.PRODUCT_PREDICATE,
    )
    policy = replace_once(
        body(connection, "configure_daily_product_policy(uuid,text,jsonb,text)"),
        "    actor_hash:=encode(sha256(convert_to(session_user,'UTF8')),'hex');",
        schema.APPROVED_POLICY_GUARD
        + "    actor_hash:=encode(sha256(convert_to(session_user,'UTF8')),'hex');",
    )
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    connection.execute(text(schema.DDL))
    for statement in schema.security_statements():
        connection.execute(text(statement))
    connection.execute(text("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner"))
    connection.execute(text("SET LOCAL ROLE gmi_auth_function_owner"))
    for definition in (schema.PROJECT, schema.COOLDOWN, availability, policy):
        connection.execute(text(definition))
    for signature in schema.SIGNATURES:
        connection.execute(text(f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC"))
    connection.execute(text(schema.BACKFILL))
    connection.execute(
        text(
            "GRANT EXECUTE ON FUNCTION gmi.project_product_personal_risk() "
            "TO gmi_schema_owner"
        )
    )
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    connection.execute(text(schema.TRIGGER))
    connection.execute(text("SET LOCAL ROLE gmi_auth_function_owner"))
    connection.execute(
        text(
            "REVOKE EXECUTE ON FUNCTION gmi.project_product_personal_risk() "
            "FROM gmi_schema_owner"
        )
    )
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    connection.execute(text("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner"))
