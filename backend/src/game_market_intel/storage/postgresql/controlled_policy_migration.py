"""SC26 to SC27 transaction; installs controls without adopting any policy."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql.administration_catalog import (
    admit_administration_catalog,
)
from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
from game_market_intel.storage.postgresql.controlled_policy_catalog import CONTRACT
from game_market_intel.storage.postgresql.controlled_policy_upgrade import install
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.source_schedule_upgrade import body


def install_successor(connection: Connection) -> None:
    admit_administration_catalog(connection)
    connection.execute(text("SET LOCAL lock_timeout='3s'"))
    connection.execute(text("SET LOCAL statement_timeout='10s'"))
    connection.execute(text("SET LOCAL ROLE gmi_auth_function_owner"))
    connection.execute(text("SELECT pg_advisory_xact_lock(18417,1)"))
    connection.execute(text("SELECT pg_advisory_xact_lock(18413,14)"))
    connection.execute(text(QUIESCENT))
    # SC26 manual claims also use the global lock. Refuse any unfinished lease
    # before installing a control path that can enable/disable those requests.
    connection.execute(text("SET LOCAL ROLE gmi_operator_function_owner"))
    connection.execute(
        text("""
DO $manual_drain$ BEGIN
    IF EXISTS(SELECT 1 FROM gmi.administration_recovery_requests r
        JOIN gmi.administration_recovery_checks c USING(request_id)
        WHERE c.result IS NULL AND (r.expires_at>clock_timestamp()
            OR c.expires_at>clock_timestamp()))
    THEN RAISE EXCEPTION 'Drain manual review before policy migration.'; END IF;
END $manual_drain$;
""")
    )
    definitions = [
        replace_once(
            body(connection, signature),
            "gmi.security_contract_version()<>'gml-security-v26-administration'",
            f"gmi.security_contract_version()<>'{CONTRACT}'",
        )
        for signature in PASSWORD_HELPERS
    ]
    install(connection)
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
