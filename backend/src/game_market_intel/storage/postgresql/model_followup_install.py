"""Install the bounded successor inside one migration-owned transaction."""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    administration_risk_inventory as inventory,
)
from game_market_intel.storage.postgresql import (
    administration_risk_review as review,
)
from game_market_intel.storage.postgresql import (
    administration_web_log_recovery as web_log,
)
from game_market_intel.storage.postgresql import (
    model_followup_accounting as fees,
)
from game_market_intel.storage.postgresql import (
    model_followup_claims as claims,
)
from game_market_intel.storage.postgresql import (
    model_followup_control as control,
)
from game_market_intel.storage.postgresql import (
    model_followup_finish as finish,
)
from game_market_intel.storage.postgresql import (
    model_followup_journal as journal,
)
from game_market_intel.storage.postgresql import (
    model_followup_schedule as schedule,
)
from game_market_intel.storage.postgresql import (
    model_followup_schema as schema,
)
from game_market_intel.storage.postgresql.administration_identity_upgrade import (
    RUNTIMES,
)
from game_market_intel.storage.postgresql.administration_upgrade import (
    PASSWORD_HELPERS,
    QUIESCENT,
)
from game_market_intel.storage.postgresql.model_capacity_upgrade import QUEUE_QUIESCENT
from game_market_intel.storage.postgresql.model_followup_catalog import CONTRACT
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.product_queue_upgrade import (
    PRODUCTS_QUIESCENT,
)
from game_market_intel.storage.postgresql.saved_read_lock_catalog import (
    CONTRACT as PREDECESSOR,
)
from game_market_intel.storage.postgresql.saved_read_lock_catalog import (
    admit_saved_read_catalog,
)
from game_market_intel.storage.postgresql.source_schedule_upgrade import body
from game_market_intel.storage.postgresql.strategy_timing_upgrade import BOUND_WORK

EXECUTION = "gmi_auth_function_owner"
ADMINISTRATION = "gmi_operator_function_owner"

# Schema owner retains DDL; logins receive only named definer entry points.
FUNCTIONS = (
    (EXECUTION, "model_followup_scope(text,uuid,text)", schema.SCOPE, None),
    (EXECUTION, inventory.SIGNATURE, inventory.READ, "gmi_administration_runtime"),
    (EXECUTION, review.APPLY_SIGNATURE, review.APPLY, "gmi_administration_runtime"),
    (EXECUTION, review.READ_SIGNATURE, review.READ, "gmi_administration_runtime"),
    (EXECUTION, web_log.RETAIN_SIGNATURE, web_log.RETAIN, "gmi_operator_runtime"),
    (EXECUTION, web_log.POST_SIGNATURE, web_log.POST, "gmi_operator_runtime"),
    (EXECUTION, "next_model_followup()", schedule.NEXT, None),
    (
        EXECUTION,
        "assess_model_followup(uuid,timestamp with time zone)",
        fees.ASSESS,
        None,
    ),
    (
        EXECUTION,
        "claim_model_followup(uuid)",
        claims.CLAIM,
        "gmi_authenticated_runtime",
    ),
    (
        EXECUTION,
        "claim_model_followup_cancel(uuid,jsonb)",
        claims.CANCEL,
        "gmi_authenticated_runtime",
    ),
    (
        EXECUTION,
        "finish_model_followup(uuid,jsonb)",
        finish.FINISH,
        "gmi_authenticated_runtime",
    ),
    (
        EXECUTION,
        "configure_model_followup(uuid,boolean,boolean)",
        control.CONFIGURE,
        "gmi_operator_runtime",
    ),
    (EXECUTION, "model_followup_stage_guard()", journal.GUARD, None),
    (EXECUTION, "close_settled_model_followup()", journal.SETTLED, None),
    (ADMINISTRATION, "assign_model_followup()", journal.ASSIGN, None),
    (ADMINISTRATION, "project_model_followup()", journal.NOTIFY, None),
)

TRANSFORMS = {
    "reconcile_model_cost(text,uuid,text,text,jsonb)": fees.model_settlement,
    "reconcile_bound_model_cost(text,uuid,text,text,jsonb)": fees.model_settlement,
    "reconcile_daily_product(text,uuid,text)": fees.daily_settlement,
    "claim_model_recovery(uuid)": schedule.automatic_claim,
    "claim_administration_recovery(uuid,uuid,uuid)": schedule.manual_claim,
    "next_model_recovery()": schedule.next_recovery,
}

TRIGGERS = (
    (
        "model_followup_stage_guard",
        "BEFORE INSERT OR UPDATE",
        "daily_product_attempts",
        """WHEN (NEW.state @? '$.stages[*].budget_assessment ? (@ != null)')""",
    ),
    ("close_settled_model_followup", "AFTER INSERT", "model_cost_recoveries", ""),
    (
        "assign_model_followup",
        "BEFORE UPDATE OF state",
        "model_followups",
        "WHEN (NEW.state<>OLD.state)",
    ),
    (
        "project_model_followup",
        "AFTER UPDATE OF state",
        "model_followups",
        "WHEN (NEW.state<>OLD.state)",
    ),
)


def install(connection: Connection) -> None:
    admit_saved_read_catalog(connection)
    sql = connection.exec_driver_sql
    sql("SET LOCAL lock_timeout='3s'")
    sql("SET LOCAL statement_timeout='10s'")
    sql(f"SET LOCAL ROLE {EXECUTION}")
    sql("SELECT pg_advisory_xact_lock(18417,1)")
    sql("SELECT pg_advisory_xact_lock(18413,14)")
    for gate in (QUIESCENT, BOUND_WORK, PRODUCTS_QUIESCENT, QUEUE_QUIESCENT):
        connection.execute(text(gate))
    sql("""DO $gate$ BEGIN IF EXISTS(SELECT 1 FROM gmi.administration_recovery_checks
       WHERE result IS NULL AND expires_at>clock_timestamp()) THEN
       RAISE EXCEPTION 'Close and drain active administration verification.';
       END IF; END $gate$""")
    changes = [
        transform(body(connection, signature))
        for signature, transform in TRANSFORMS.items()
    ]
    unsent = review.single_unsent(
        body(connection, "reap_official_web_unsent_internal()")
    )
    for signature in PASSWORD_HELPERS:
        changes.append(
            replace_once(
                body(connection, signature),
                f"gmi.security_contract_version()<>'{PREDECESSOR}'",
                f"gmi.security_contract_version()<>'{CONTRACT}'",
            )
        )
    immutable = replace_once(
        body(connection, "daily_product_attempt_immutable()"),
        "'native_language'\n        ] LOOP",
        "'native_language','budget_assessment'\n        ] LOOP",
    )
    sql("SET LOCAL ROLE gmi_schema_owner")
    connection.execute(text(schema.DDL))
    connection.execute(text(web_log.DDL))
    connection.execute(text(review.DDL))
    connection.execute(text(immutable))
    for table, privileges in (
        ("administration_web_log_evidence", "SELECT,INSERT"),
        ("administration_web_log_postings", "SELECT,INSERT"),
        (review.TABLE, "SELECT,INSERT"),
        ("model_followup_control", "SELECT,UPDATE"),
        ("model_followup_changes", "SELECT,INSERT"),
        ("model_followups", "SELECT,INSERT,UPDATE"),
        ("model_followup_reads", "SELECT,INSERT,UPDATE"),
    ):
        sql(f"ALTER TABLE gmi.{table} ENABLE ROW LEVEL SECURITY")
        sql(f"ALTER TABLE gmi.{table} FORCE ROW LEVEL SECURITY")
        sql(f"REVOKE ALL ON gmi.{table} FROM {RUNTIMES}")
        sql(f"GRANT {privileges} ON gmi.{table} TO {EXECUTION}")
        sql(
            f"CREATE POLICY model_followup_execution ON gmi.{table} TO {EXECUTION} "
            "USING(true) WITH CHECK(true)"
        )
    sql(
        "ALTER TABLE gmi.administration_incident_events "
        "DROP CONSTRAINT administration_incident_events_event_check"
    )
    sql("""ALTER TABLE gmi.administration_incident_events
        ADD CONSTRAINT administration_incident_events_event_check
        CHECK(event IN ('product_stopped','product_updated','execution_isolated',
        'remote_status_known','recovery_waiting','recovery_leased',
        'recovery_provisioned','recovery_settled','verification_finished',
        'cost_settled','recovery_snapshot','followup_manual','followup_overdue',
        'followup_assessed','followup_settled','followup_financial_exception'))""")
    for principal in (EXECUTION, ADMINISTRATION):
        sql(f"GRANT CREATE ON SCHEMA gmi TO {principal}")
        sql(f"SET LOCAL ROLE {principal}")
        for owner, signature, definition, grantee in FUNCTIONS:
            if owner != principal:
                continue
            connection.execute(text(definition))
            sql(f"REVOKE ALL ON FUNCTION gmi.{signature} FROM {RUNTIMES}")
            if grantee:
                sql(f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO {grantee}")
            if signature.endswith("()") and signature.removesuffix("()") in {
                t[0] for t in TRIGGERS
            }:
                sql(f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO gmi_schema_owner")
        if principal == EXECUTION:
            connection.execute(text(unsent))
            sql(f"REVOKE ALL ON FUNCTION gmi.{review.UNSENT_SIGNATURE} FROM {RUNTIMES}")
            for definition in changes:
                connection.execute(text(definition))
            sql(
                "CREATE OR REPLACE FUNCTION gmi.security_contract_version() "
                "RETURNS text LANGUAGE sql IMMUTABLE PARALLEL SAFE SECURITY INVOKER "
                "SET search_path=pg_catalog "
                f"AS $contract$ SELECT '{CONTRACT}'::text $contract$;"
            )
        sql("SET LOCAL ROLE gmi_schema_owner")
        sql(f"REVOKE CREATE ON SCHEMA gmi FROM {principal}")
    immutable_signature = "gmi.immutable_official_web_recovery_internal()"
    temporary_execute = not connection.scalar(
        text("SELECT has_function_privilege('gmi_schema_owner',:signature,'EXECUTE')"),
        {"signature": immutable_signature},
    )
    if temporary_execute:
        sql(f"SET LOCAL ROLE {EXECUTION}")
        sql(f"GRANT EXECUTE ON FUNCTION {immutable_signature} TO gmi_schema_owner")
        sql("SET LOCAL ROLE gmi_schema_owner")
    for table in (
        review.TABLE,
        "administration_web_log_postings",
        "administration_web_log_evidence",
    ):
        sql(
            f"CREATE TRIGGER preserve_{table} BEFORE UPDATE OR DELETE ON gmi.{table} "
            f"FOR EACH ROW EXECUTE FUNCTION {immutable_signature}"
        )
    if temporary_execute:
        sql(f"SET LOCAL ROLE {EXECUTION}")
        sql(f"REVOKE EXECUTE ON FUNCTION {immutable_signature} FROM gmi_schema_owner")
        sql("SET LOCAL ROLE gmi_schema_owner")
    for name, when, table, condition in TRIGGERS:
        sql(
            f"CREATE TRIGGER {name} {when} ON gmi.{table} FOR EACH ROW {condition} "
            f"EXECUTE FUNCTION gmi.{name}()"
        )
    for owner, signature, _, _ in FUNCTIONS:
        if signature.removesuffix("()") in {t[0] for t in TRIGGERS}:
            sql(f"SET LOCAL ROLE {owner}")
            sql(f"REVOKE EXECUTE ON FUNCTION gmi.{signature} FROM gmi_schema_owner")
    sql("RESET ROLE")
