"""Atomic SC27 successor; installation alone never restores an account."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import account_restoration_schema as schema
from game_market_intel.storage.postgresql.account_restoration_catalog import CONTRACT
from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
from game_market_intel.storage.postgresql.controlled_policy_catalog import (
    admit_controlled_policy_catalog,
)
from game_market_intel.storage.postgresql.controlled_policy_upgrade import RUNTIMES
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.source_schedule_upgrade import body

OWNER = "gmi_operator_function_owner"


def install(connection: Connection) -> None:
    admit_controlled_policy_catalog(connection)
    connection.execute(text("SET LOCAL lock_timeout='3s'"))
    connection.execute(text("SET LOCAL statement_timeout='10s'"))
    connection.execute(text("SET LOCAL ROLE gmi_auth_function_owner"))
    connection.execute(text("SELECT pg_advisory_xact_lock(18417,1)"))
    connection.execute(text("SELECT pg_advisory_xact_lock(18413,14)"))
    connection.execute(text(QUIESCENT))
    definitions = [
        replace_once(
            body(connection, signature),
            "gmi.security_contract_version()<>'gml-security-v27-controlled-policy'",
            f"gmi.security_contract_version()<>'{CONTRACT}'",
        )
        for signature in PASSWORD_HELPERS
    ]
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    connection.execute(text(schema.DDL))
    for statement in (
        f"ALTER TABLE gmi.{schema.TABLE} ENABLE ROW LEVEL SECURITY",
        f"ALTER TABLE gmi.{schema.TABLE} FORCE ROW LEVEL SECURITY",
        f"REVOKE ALL ON gmi.{schema.TABLE} FROM {RUNTIMES}",
        f"GRANT SELECT,INSERT ON gmi.{schema.TABLE} TO {OWNER}",
        f"CREATE POLICY restoration_owner ON gmi.{schema.TABLE} "
        f"TO {OWNER} USING(true) WITH CHECK(true)",
    ):
        connection.execute(text(statement))
    for table in ("private_research_members", "designated_test_accounts"):
        connection.execute(
            text(f"GRANT SELECT(owner_user_id,enabled) ON gmi.{table} TO {OWNER}")
        )
        connection.execute(
            text(
                f"CREATE POLICY restoration_read ON gmi.{table} "
                f"FOR SELECT TO {OWNER} USING(true)"
            )
        )
    connection.execute(text(f"GRANT CREATE ON SCHEMA gmi TO {OWNER}"))
    connection.execute(text(f"SET LOCAL ROLE {OWNER}"))
    connection.execute(text(schema.RESTORE))
    connection.execute(
        text(f"REVOKE ALL ON FUNCTION gmi.{schema.SIGNATURE} FROM {RUNTIMES}")
    )
    connection.execute(
        text(
            f"GRANT EXECUTE ON FUNCTION gmi.{schema.SIGNATURE} TO gmi_operator_runtime"
        )
    )
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    connection.execute(text(f"REVOKE CREATE ON SCHEMA gmi FROM {OWNER}"))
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
