"""Install disabled terminal source-fee discovery. Existing holds stay in place."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    administration_web_log_recovery as manual,
)
from game_market_intel.storage.postgresql import closed_web_fee_claims as reads
from game_market_intel.storage.postgresql import closed_web_fee_control as control
from game_market_intel.storage.postgresql import closed_web_fee_posting as posting
from game_market_intel.storage.postgresql import closed_web_fee_queue as queue
from game_market_intel.storage.postgresql import closed_web_fee_schedule as schedule
from game_market_intel.storage.postgresql import late_usage_wait_catalog as prior
from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
from game_market_intel.storage.postgresql.model_capacity_upgrade import QUEUE_QUIESCENT
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.product_queue_upgrade import (
    PRODUCTS_QUIESCENT,
)
from game_market_intel.storage.postgresql.source_schedule_upgrade import body
from game_market_intel.storage.postgresql.strategy_timing_upgrade import BOUND_WORK

CONTRACT = "gml-security-v80-closed-source-fees"

# The website and background share a database principal. Each unattended entry
# requires a fresh transaction without an account or password-session binding.
_BACKGROUND_BEGIN = """BEGIN
    IF current_setting('transaction_isolation') <> 'read committed'
       OR NULLIF(current_setting('app.current_user_id',true),'') IS NOT NULL
       OR NULLIF(current_setting('app.password_session_id',true),'') IS NOT NULL
       OR NULLIF(current_setting('app.password_credential_digest',true),'') IS NOT NULL
       OR NULLIF(current_setting('app.password_policy_version',true),'') IS NOT NULL
    THEN RAISE EXCEPTION 'Financial follow-up needs background authority.'
         USING ERRCODE='42501'; END IF;
"""

RUNTIME = {
    "discover_closed_web_fees()": queue.DISCOVER,
    "claim_closed_web_fee(uuid,text)": reads.CLAIM,
    "closed_web_fee_turn(uuid,text,integer)": reads.TURN,
    "record_closed_web_fee(uuid,text,jsonb,text,timestamp with time zone)": (
        reads.ACKNOWLEDGE
    ),
    "assess_closed_web_fee(uuid)": reads.ASSESS,
}
CONTROL = "configure_closed_web_fee_followup(uuid,boolean,boolean)"
AUTH = "gmi_auth_function_owner"
OPERATOR = "gmi_operator_function_owner"

_TABLE_ACCESS = {
    "closed_web_fee_control": {AUTH: "SELECT,UPDATE", OPERATOR: "SELECT,UPDATE"},
    "closed_web_fee_cases": {AUTH: "SELECT,INSERT,UPDATE"},
    "closed_web_fee_reads": {AUTH: "SELECT,INSERT,UPDATE"},
    "closed_web_fee_changes": {OPERATOR: "SELECT,INSERT"},
}


def install(connection: Connection) -> None:
    sql = connection.exec_driver_sql
    sql("SET LOCAL lock_timeout='3s'")
    sql("SET LOCAL statement_timeout='10s'")
    prior.admit_catalog(connection)
    sql(f"SET LOCAL ROLE {AUTH}")
    sql("SELECT pg_advisory_xact_lock(18417,1)")
    sql("SELECT pg_advisory_xact_lock(18413,14)")
    for gate in (QUIESCENT, BOUND_WORK, PRODUCTS_QUIESCENT, QUEUE_QUIESCENT):
        connection.execute(text(gate))
    for table in (
        "paired_followup_cases",
        "paired_report_cases",
        "quality_study_cases",
    ):
        if connection.scalar(
            text(f"""SELECT EXISTS(SELECT FROM gmi.{table}
            WHERE stopped_at IS NULL
               OR (reserved_at IS NOT NULL AND released_at IS NULL
                   AND settled_at IS NULL)
            )""")
        ):
            raise ValueError("An experiment still requires recovery.")
    if connection.scalar(
        text("""
        SELECT EXISTS(SELECT FROM gmi.saved_event_reviews
         WHERE registered_at IS NOT NULL AND settled_at IS NULL AND abandonment IS NULL)
        OR EXISTS(SELECT FROM gmi.paired_followup_cases
         WHERE invoked_at IS NOT NULL AND settled_at IS NULL)
        OR EXISTS(SELECT FROM gmi.paired_report_cases
         WHERE invoked_at IS NOT NULL AND settled_at IS NULL)
    """)
    ):
        raise ValueError("A review still requires recovery.")

    sql(f"SET LOCAL ROLE {OPERATOR}")
    if connection.scalar(
        text("""SELECT EXISTS(SELECT FROM gmi.price_refresh
        WHERE state IN ('waiting','sent_unconfirmed','received'))""")
    ):
        raise ValueError("A price update still requires recovery.")

    sql("SET LOCAL ROLE gmi_schema_owner")
    queue_core, queue_entry = schedule.split_queue(
        body(connection, schedule.PUBLIC_SIGNATURE)
    )
    post_core, post_entry = posting.posting_functions(
        body(connection, manual.POST_SIGNATURE)
    )
    private = {
        schedule.SIGNATURE: queue_core,
        "post_closed_web_fee_internal(uuid,uuid,uuid,uuid)": post_core,
        manual.RETAIN_SIGNATURE.replace(
            "retain_verified_web_log", "retain_closed_web_fee_internal"
        ): posting.retain_core(body(connection, manual.RETAIN_SIGNATURE)),
        "finish_closed_web_fee_internal(uuid,text)": queue.CLOSE,
    }
    sql(queue.DDL)
    sql(control.AUDIT)
    sql(posting.AUDIT, execution_options={"no_parameters": True})
    schedule.allow_receipt_turns(connection)
    for table, access in _TABLE_ACCESS.items():
        sql(f"ALTER TABLE gmi.{table} ENABLE ROW LEVEL SECURITY")
        sql(f"ALTER TABLE gmi.{table} FORCE ROW LEVEL SECURITY")
        for role, grants in access.items():
            sql(f"GRANT {grants} ON gmi.{table} TO {role}")
            sql(
                f"CREATE POLICY {role} ON gmi.{table} TO {role} "
                "USING(true) WITH CHECK(true)"
            )

    sql(f"GRANT CREATE ON SCHEMA gmi TO {AUTH},{OPERATOR}")
    sql(f"SET LOCAL ROLE {AUTH}")
    for signature, definition in (private | RUNTIME).items():
        if signature in RUNTIME:
            definition = replace_once(definition, "\nBEGIN\n", "\n" + _BACKGROUND_BEGIN)
        sql(definition, execution_options={"no_parameters": True})
        sql(f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC")
        if signature in RUNTIME:
            sql(
                f"GRANT EXECUTE ON FUNCTION gmi.{signature} "
                "TO gmi_authenticated_runtime"
            )
    for definition in (queue_entry, post_entry):
        sql(definition, execution_options={"no_parameters": True})
    for signature in PASSWORD_HELPERS:
        updated = replace_once(
            body(connection, signature),
            f"gmi.security_contract_version()<>'{prior.CONTRACT}'",
            f"gmi.security_contract_version()<>'{CONTRACT}'",
        )
        sql(updated, execution_options={"no_parameters": True})
    sql(
        "CREATE OR REPLACE FUNCTION gmi.security_contract_version() "
        "RETURNS text LANGUAGE sql IMMUTABLE PARALLEL SAFE SECURITY INVOKER "
        f"SET search_path=pg_catalog AS $c$ SELECT '{CONTRACT}'::text $c$"
    )
    sql(f"SET LOCAL ROLE {OPERATOR}")
    sql(control.CONFIGURE, execution_options={"no_parameters": True})
    sql(f"REVOKE ALL ON FUNCTION gmi.{CONTROL} FROM PUBLIC")
    sql(f"GRANT EXECUTE ON FUNCTION gmi.{CONTROL} TO gmi_operator_runtime")
    sql("SET LOCAL ROLE gmi_schema_owner")
    sql(f"REVOKE CREATE ON SCHEMA gmi FROM {AUTH},{OPERATOR}")
    sql("RESET ROLE")
