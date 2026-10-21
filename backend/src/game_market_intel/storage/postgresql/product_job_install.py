"""Unfrozen durable-queue components; no runtime activation or public grant.

Only a controlled successor or labelled isolated verifier may call this installer.
It does not replace predecessor verification, quiescence or the catalog freeze.
"""

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import (
    password_revalidation_probe as password_probe,
)
from game_market_intel.storage.postgresql import product_job_accounting as accounting
from game_market_intel.storage.postgresql import product_job_admission as admission
from game_market_intel.storage.postgresql import (
    product_job_application_writes as writes,
)
from game_market_intel.storage.postgresql import product_job_cancel as cancel
from game_market_intel.storage.postgresql import product_job_claims as claims
from game_market_intel.storage.postgresql import product_job_execution as execution
from game_market_intel.storage.postgresql import product_job_execution_install as fences
from game_market_intel.storage.postgresql import product_job_publication as publication
from game_market_intel.storage.postgresql import product_job_reads as reads
from game_market_intel.storage.postgresql import product_job_reauthorization as reauth
from game_market_intel.storage.postgresql import product_job_recovery as recovery
from game_market_intel.storage.postgresql import product_job_resume as resume
from game_market_intel.storage.postgresql import product_job_schema as schema
from game_market_intel.storage.postgresql import product_job_source as source
from game_market_intel.storage.postgresql import product_job_start as start
from game_market_intel.storage.postgresql import product_job_terminal as terminal
from game_market_intel.storage.postgresql import product_queue_control as control
from game_market_intel.storage.postgresql.source_schedule_upgrade import body


def install_components(connection: Connection) -> None:
    """Caller owns the atomic transaction and exact predecessor authority."""
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(schema.DDL)
    for statement in schema.security_statements():
        connection.exec_driver_sql(statement)
    connection.exec_driver_sql(
        "GRANT INSERT ON gmi.daily_product_days,gmi.daily_product_attempts "
        "TO gmi_auth_function_owner"
    )
    connection.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    for definition in (
        schema.IMMUTABLE,
        reads.PUBLIC,
        reads.READ,
        reads.REPLAY,
        reads.LIST,
        accounting.HOLDS,
        accounting.GUARD,
        admission.QUOTE,
        admission.ALLOWANCE,
        admission.PREFLIGHT,
        admission.ADMIT,
        cancel.CANCEL,
        claims.AUTH,
        resume.PLAN_SESSION,
        resume.COLLECTION,
        resume.EXTENSION,
        resume.ELIGIBLE,
        resume.RESUME,
        claims.CLAIM,
        claims.RENEW,
        claims.REJECT,
        reauth.REAUTHORIZE,
        reauth.REFRESH,
        start.START,
        source.LEASE,
        source.SOURCE,
        execution.REQUIRE,
        execution.OPERATION,
        recovery.RECONCILE,
        writes.REQUIRE,
        writes.GUARD,
        publication.REQUIRE,
        publication.GUARD,
        publication.CHECKPOINT,
        terminal.PROJECT,
        control.READ,
        control.CONFIGURE,
    ):
        connection.execute(text(definition))
    for signature in (
        reads.PUBLIC_SIGNATURE,
        reads.READ_SIGNATURE,
        reads.REPLAY_SIGNATURE,
        reads.LIST_SIGNATURE,
        accounting.HOLDS_SIGNATURE,
        accounting.GUARD_SIGNATURE,
        admission.QUOTE_SIGNATURE,
        admission.ALLOWANCE_SIGNATURE,
        admission.PREFLIGHT_SIGNATURE,
        admission.SIGNATURE,
        cancel.SIGNATURE,
        claims.AUTH_SIGNATURE,
        resume.PLAN_SESSION_SIGNATURE,
        resume.COLLECTION_SIGNATURE,
        resume.EXTENSION_SIGNATURE,
        resume.ELIGIBLE_SIGNATURE,
        resume.SIGNATURE,
        claims.CLAIM_SIGNATURE,
        claims.RENEW_SIGNATURE,
        claims.REJECT_SIGNATURE,
        reauth.SIGNATURE,
        reauth.REFRESH_SIGNATURE,
        start.SIGNATURE,
        source.LEASE_SIGNATURE,
        source.SOURCE_SIGNATURE,
        execution.REQUIRE_SIGNATURE,
        execution.OPERATION_SIGNATURE,
        recovery.SIGNATURE,
        writes.REQUIRE_SIGNATURE,
        writes.GUARD_SIGNATURE,
        publication.REQUIRE_SIGNATURE,
        publication.GUARD_SIGNATURE,
        publication.CHECKPOINT_SIGNATURE,
        terminal.SIGNATURE,
        control.READ_SIGNATURE,
        control.CONFIGURE_SIGNATURE,
    ):
        connection.exec_driver_sql(
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC"
        )
    for signature in (
        reads.READ_SIGNATURE,
        reads.REPLAY_SIGNATURE,
        reads.LIST_SIGNATURE,
        accounting.HOLDS_SIGNATURE,
        admission.PREFLIGHT_SIGNATURE,
        admission.SIGNATURE,
        cancel.SIGNATURE,
        claims.CLAIM_SIGNATURE,
        claims.RENEW_SIGNATURE,
        claims.REJECT_SIGNATURE,
        reauth.SIGNATURE,
        reauth.REFRESH_SIGNATURE,
        start.SIGNATURE,
        resume.SIGNATURE,
        recovery.SIGNATURE,
        writes.REQUIRE_SIGNATURE,
        publication.CHECKPOINT_SIGNATURE,
    ):
        connection.exec_driver_sql(
            f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO gmi_authenticated_runtime"
        )
    for signature in (control.READ_SIGNATURE, control.CONFIGURE_SIGNATURE):
        connection.exec_driver_sql(
            f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO gmi_operator_runtime"
        )
    for signature in (
        "product_job_transition_guard()",
        accounting.GUARD_SIGNATURE,
        writes.GUARD_SIGNATURE,
        publication.GUARD_SIGNATURE,
        terminal.SIGNATURE,
    ):
        connection.exec_driver_sql(
            f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO gmi_schema_owner"
        )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(schema.TRIGGER)
    connection.exec_driver_sql(accounting.TRIGGER)
    connection.exec_driver_sql(writes.TRIGGER)
    connection.exec_driver_sql(publication.TRIGGER)
    connection.exec_driver_sql(terminal.TRIGGER)
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    for signature in (
        "product_job_transition_guard()",
        accounting.GUARD_SIGNATURE,
        writes.GUARD_SIGNATURE,
        publication.GUARD_SIGNATURE,
        terminal.SIGNATURE,
    ):
        connection.exec_driver_sql(
            f"REVOKE EXECUTE ON FUNCTION gmi.{signature} FROM gmi_schema_owner"
        )
    fences.install(connection)
    for signature, alias, negative, indent in resume.PLAN_SESSION_HOOKS:
        connection.execute(
            text(
                resume.plan_session_body(
                    body(connection, signature), alias, negative, indent
                )
            )
        )
    connection.execute(
        text(resume.inspection_body(body(connection, resume.INSPECTION_SIGNATURE)))
    )
    connection.execute(
        text(recovery.settlement_body(body(connection, recovery.SETTLEMENT_SIGNATURE)))
    )
    connection.execute(
        text(recovery.wakeup_body(body(connection, recovery.WAKEUP_SIGNATURE)))
    )
    connection.execute(
        text(recovery.claim_body(body(connection, recovery.CLAIM_SIGNATURE)))
    )
    # Existing function ACLs survive CREATE OR REPLACE.
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(
        "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner"
    )
    connection.exec_driver_sql("RESET ROLE")
    password_probe.install(connection)
