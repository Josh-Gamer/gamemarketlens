"""Install the per-session device policy in a caller-owned migration transaction."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.authentication.research_session_policy import V1, V2, V3, V4
from game_market_intel.storage.postgresql import (
    device_session_activity as activity,
)
from game_market_intel.storage.postgresql import (
    device_session_administration as administration,
)
from game_market_intel.storage.postgresql import (
    device_session_issuance as issuance,
)


def install_components(connection: Connection) -> None:
    """The enclosing migration owns catalog admission, quiescence and its marker."""
    password = issuance.password_issuance(connection) + activity.password_activity(
        connection
    )
    auth = activity.auth_activity(connection)
    management = administration.definitions(connection)
    sql = connection.exec_driver_sql
    sql("SET LOCAL ROLE gmi_schema_owner")
    for table in ("password_session_evidence", "password_cost_bindings"):
        constraint = f"{table}_policy_version_check"
        sql(
            f"ALTER TABLE gmi.{table} DROP CONSTRAINT {constraint}, "
            f"ADD CONSTRAINT {constraint} "
            f"CHECK(policy_version IN ('{V1}','{V2}','{V3}','{V4}'))"
        )
    sql(
        "ALTER TABLE gmi.password_session_evidence "
        "DROP CONSTRAINT password_session_evidence_deadline_check, "
        "ADD CONSTRAINT password_session_evidence_deadline_check "
        "CHECK(isfinite(deadline) AND deadline<=to_timestamp(auth_time)+"
        f"CASE policy_version WHEN '{V1}' THEN interval '300 seconds' "
        f"WHEN '{V4}' THEN interval '168 hours' ELSE interval '4 hours' END)"
    )
    sql(
        "GRANT SELECT(policy_version) ON gmi.password_session_evidence "
        "TO gmi_operator_function_owner"
    )
    for role, definitions in (
        ("gmi_operator_function_owner", [issuance.DEADLINE, *management]),
        ("gmi_password_function_owner", password),
        ("gmi_auth_function_owner", auth),
    ):
        sql(f"GRANT CREATE ON SCHEMA gmi TO {role}")
        sql(f"SET LOCAL ROLE {role}")
        for definition in definitions:
            connection.execute(text(definition))
        if role == "gmi_operator_function_owner":
            function = f"gmi.{issuance.DEADLINE_SIGNATURE}"
            sql(f"REVOKE ALL ON FUNCTION {function} FROM PUBLIC")
            sql(f"GRANT EXECUTE ON FUNCTION {function} TO gmi_password_function_owner")
        sql("SET LOCAL ROLE gmi_schema_owner")
        sql(f"REVOKE CREATE ON SCHEMA gmi FROM {role}")
    sql("RESET ROLE")
