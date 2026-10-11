"""Atomic SC25 successor composition; no login, grant or policy activation."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    administration_admission_upgrade,
    administration_allowance_upgrade,
    administration_identity_upgrade,
    administration_incident_upgrade,
    administration_recovery_upgrade,
    administration_web_upgrade,
    public_product_risk_upgrade,
    saved_image_read_catalog,
)
from game_market_intel.storage.postgresql.administration_catalog import CONTRACT
from game_market_intel.storage.postgresql.administration_principal import (
    require_runtime_role,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.session_idle60_catalog import (
    admit_session_idle60_catalog,
)
from game_market_intel.storage.postgresql.source_schedule_upgrade import body

PASSWORD_HELPERS = (
    "adopt_password_revalidation(uuid,text,text,text,text,text,text,text,text,"
    "uuid[],integer,integer)",
    "expand_password_revalidation(uuid,uuid)",
    "adopt_password_absence(uuid)",
    "transition_research_session_policy(uuid,text,text,text,text,text,text)",
)
QUIESCENT = """
DO $quiescent$ BEGIN
    PERFORM 1 FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    IF EXISTS(SELECT 1 FROM gmi.research_cost_control WHERE enabled OR active_count<>0)
       OR EXISTS(SELECT 1 FROM gmi.model_queue
            WHERE state IN ('waiting','ready','running','recovering'))
       OR EXISTS(SELECT 1 FROM gmi.source_turns WHERE state IN ('waiting','running'))
       OR EXISTS(SELECT 1 FROM gmi.model_recovery_jobs WHERE state='leased')
    THEN RAISE EXCEPTION 'Close and drain before administration migration.'; END IF;
END $quiescent$;
"""


def finalize(connection: Connection) -> None:
    """Preserve adoption APIs and their ACL while advancing exact marker guards."""
    definitions = [
        replace_once(
            body(connection, signature),
            "gmi.security_contract_version()<>'gml-security-v25-session-idle60'",
            f"gmi.security_contract_version()<>'{CONTRACT}'",
        )
        for signature in PASSWORD_HELPERS
    ]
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


def install(connection: Connection) -> None:
    """Caller owns the transaction; wrong predecessor or active work refuses."""
    admit_session_idle60_catalog(connection)
    require_runtime_role(connection)
    connection.execute(text("SET LOCAL lock_timeout='3s'"))
    connection.execute(text("SET LOCAL statement_timeout='10s'"))
    connection.execute(text("SET LOCAL ROLE gmi_auth_function_owner"))
    connection.execute(text("SELECT pg_advisory_xact_lock(18417,1)"))
    connection.execute(text("SELECT pg_advisory_xact_lock(18413,14)"))
    connection.execute(text(QUIESCENT))
    # SC18+ installations may already carry this additive, read-only capability.
    # Verify it exactly when present; install it inside this transaction otherwise.
    saved_image_read_catalog.install(connection)
    administration_identity_upgrade.install(connection)
    public_product_risk_upgrade.install(connection)
    administration_allowance_upgrade.install(connection)
    administration_incident_upgrade.install(connection)
    administration_admission_upgrade.install(connection)
    administration_recovery_upgrade.install(connection)
    administration_web_upgrade.install(connection)
    finalize(connection)
