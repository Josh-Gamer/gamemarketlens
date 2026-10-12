"""Atomic SC28 successor; no read markers, grants or policy switches are changed."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    administration_notification_batches as batches,
)
from game_market_intel.storage.postgresql import (
    administration_notification_reads as reads,
)
from game_market_intel.storage.postgresql import (
    administration_notification_schema as schema,
)
from game_market_intel.storage.postgresql.account_restoration_catalog import (
    admit_restoration_catalog,
)
from game_market_intel.storage.postgresql.administration_identity_upgrade import OWNER
from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
from game_market_intel.storage.postgresql.controlled_policy_upgrade import RUNTIMES
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.source_schedule_upgrade import body

CONTRACT = "gml-security-v29-administration-notifications"
FUNCTIONS = (*schema.FUNCTIONS, *reads.FUNCTIONS, *batches.FUNCTIONS)
TABLES = (schema.TABLE, batches.TABLE)


def install(connection: Connection) -> None:
    admit_restoration_catalog(connection)
    connection.execute(text("SET LOCAL lock_timeout='3s'"))
    connection.execute(text("SET LOCAL statement_timeout='10s'"))
    connection.execute(text("SET LOCAL ROLE gmi_auth_function_owner"))
    connection.execute(text("SELECT pg_advisory_xact_lock(18417,1)"))
    connection.execute(text("SELECT pg_advisory_xact_lock(18413,14)"))
    connection.execute(text(QUIESCENT))
    definitions = [
        replace_once(
            body(connection, signature),
            "gmi.security_contract_version()<>'gml-security-v28-account-restoration'",
            f"gmi.security_contract_version()<>'{CONTRACT}'",
        )
        for signature in PASSWORD_HELPERS
    ]
    # Predecessor catalog admission fixes the exact starting constraint.
    constraint = connection.execute(
        text(
            "SELECT pg_get_constraintdef(oid) FROM pg_constraint "
            "WHERE conrelid='gmi.administration_audit'::regclass "
            "AND conname='administration_audit_kind_check'"
        )
    ).scalar_one()
    constraint = replace_once(
        str(constraint),
        "'incident_attention_acknowledged'::text",
        "'incident_attention_acknowledged'::text,"
        "'notifications_captured'::text,'notifications_acknowledged'::text",
    )
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    connection.execute(text(schema.DDL + batches.DDL))
    connection.execute(
        text(
            "ALTER TABLE gmi.administration_audit "
            "DROP CONSTRAINT administration_audit_kind_check"
        )
    )
    connection.execute(
        text(
            "ALTER TABLE gmi.administration_audit "
            f"ADD CONSTRAINT administration_audit_kind_check {constraint}"
        )
    )
    for table in TABLES:
        permissions = (
            "SELECT,INSERT" if table == schema.TABLE else "SELECT,INSERT,UPDATE"
        )
        for statement in (
            f"ALTER TABLE gmi.{table} ENABLE ROW LEVEL SECURITY",
            f"ALTER TABLE gmi.{table} FORCE ROW LEVEL SECURITY",
            f"REVOKE ALL ON gmi.{table} FROM {RUNTIMES}",
            f"GRANT {permissions} ON gmi.{table} TO {OWNER}",
            f"CREATE POLICY administration_notification_owner ON gmi.{table} "
            f"TO {OWNER} USING(true) WITH CHECK(true)",
        ):
            connection.execute(text(statement))
    connection.execute(text(f"GRANT CREATE ON SCHEMA gmi TO {OWNER}"))
    connection.execute(text(f"SET LOCAL ROLE {OWNER}"))
    for signature, definition, external in FUNCTIONS:
        # Trusted static DDL contains literal colon keys, not bind parameters.
        connection.exec_driver_sql(
            definition, execution_options={"no_parameters": True}
        )
        connection.execute(
            text(f"REVOKE ALL ON FUNCTION gmi.{signature} FROM {RUNTIMES}")
        )
        if external:
            connection.execute(
                text(
                    f"GRANT EXECUTE ON FUNCTION gmi.{signature} "
                    "TO gmi_administration_runtime,gmi_operator_runtime"
                )
            )
    connection.execute(text(schema.BACKFILL))
    signature = "project_administration_notification()"
    connection.execute(
        text(f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO gmi_schema_owner")
    )
    connection.execute(text("SET LOCAL ROLE gmi_schema_owner"))
    connection.execute(text(schema.TRIGGER))
    connection.execute(text(f"REVOKE CREATE ON SCHEMA gmi FROM {OWNER}"))
    connection.execute(text(f"SET LOCAL ROLE {OWNER}"))
    connection.execute(
        text(f"REVOKE EXECUTE ON FUNCTION gmi.{signature} FROM gmi_schema_owner")
    )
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
