"""SC29 successor: exact-bound completion only; no quota or identity changes."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    daily_product_completion_schema as schema,
)
from game_market_intel.storage.postgresql.administration_notification_catalog import (
    admit_notification_catalog,
)
from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
from game_market_intel.storage.postgresql.controlled_policy_upgrade import RUNTIMES
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.source_schedule_upgrade import body

CONTRACT = "gml-security-v30-bound-completion"


def install(connection: Connection) -> None:
    admit_notification_catalog(connection)
    connection.execute(text("SET LOCAL lock_timeout='3s'"))
    connection.execute(text("SET LOCAL statement_timeout='10s'"))
    connection.execute(text("SET LOCAL ROLE gmi_auth_function_owner"))
    connection.execute(text("SELECT pg_advisory_xact_lock(18417,1)"))
    connection.execute(text("SELECT pg_advisory_xact_lock(18413,14)"))
    connection.execute(text(QUIESCENT))
    definitions = [
        replace_once(
            body(connection, signature),
            "gmi.security_contract_version()<>'gml-security-v29-administration-notifications'",
            f"gmi.security_contract_version()<>'{CONTRACT}'",
        )
        for signature in PASSWORD_HELPERS
    ]
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    connection.execute(text("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner"))
    connection.execute(text("SET LOCAL ROLE gmi_auth_function_owner"))
    connection.exec_driver_sql(schema.RECORD, execution_options={"no_parameters": True})
    connection.execute(
        text(f"REVOKE ALL ON FUNCTION gmi.{schema.SIGNATURE} FROM {RUNTIMES}")
    )
    connection.execute(
        text(
            f"GRANT EXECUTE ON FUNCTION gmi.{schema.SIGNATURE} "
            "TO gmi_authenticated_runtime"
        )
    )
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
