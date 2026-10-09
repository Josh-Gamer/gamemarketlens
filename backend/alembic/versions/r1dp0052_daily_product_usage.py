"""Daily product reservations and audited policy versions; inactive on adoption."""

from collections.abc import Sequence

from sqlalchemy import text

from alembic import op
from game_market_intel.storage.postgresql import daily_product_close_schema as closing
from game_market_intel.storage.postgresql import daily_product_expiry_schema as expiry
from game_market_intel.storage.postgresql import daily_product_lock_order as lock_order
from game_market_intel.storage.postgresql import (
    daily_product_operation_schema as operations,
)
from game_market_intel.storage.postgresql import daily_product_policy_schema as policy
from game_market_intel.storage.postgresql import (
    daily_product_reconciliation_schema as late,
)
from game_market_intel.storage.postgresql import daily_product_schema as schema
from game_market_intel.storage.postgresql import model_abandonment_schema as abandonment
from game_market_intel.storage.postgresql.automatic_recovery_catalog import (
    admit_automatic_recovery,
)
from game_market_intel.storage.postgresql.model_queue_reconciliation import (
    settlement_guard,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

revision: str = "r1dp0052"
down_revision: str | Sequence[str] | None = "r1ar0051"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    admit_automatic_recovery(connection)
    op.execute("SET LOCAL lock_timeout='3s'")
    op.execute("SET LOCAL statement_timeout='10s'")
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    op.execute("""
DO $quiescent$ BEGIN
    PERFORM gmi.password_policy_lock();
    PERFORM 1 FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    IF EXISTS(SELECT 1 FROM gmi.research_cost_control WHERE enabled OR active_count<>0)
       OR EXISTS(SELECT 1 FROM gmi.model_queue
            WHERE state IN ('waiting','ready','running','recovering'))
    THEN RAISE EXCEPTION 'Close and drain before daily product migration.'; END IF;
END $quiescent$;
""")
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute(schema.DDL)
    op.execute(schema.IMMUTABLE)
    op.execute(operations.DDL)
    op.execute(policy.DDL)
    op.execute(abandonment.DDL)
    for statement in (
        *schema.security_statements(),
        *policy.security_statements(),
        *abandonment.security_statements(),
        *expiry.security_statements(),
    ):
        op.execute(statement)
    op.execute("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    op.execute(policy.configure_statement())
    op.execute(abandonment.ABANDON)
    op.execute(late.RECONCILE)
    op.execute(operations.LOCK)
    lock_order.ordered_commands(connection)
    op.execute(operations.GATE)
    op.execute(operations.FENCED)
    for signature in (
        operations.LOCK_SIGNATURE,
        operations.GATE_SIGNATURE,
        operations.FENCED_SIGNATURE,
    ):
        op.execute(f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC")
    for signature in (operations.LOCK_SIGNATURE, operations.GATE_SIGNATURE):
        op.execute(
            f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO gmi_authenticated_runtime"
        )
    op.execute(closing.SYNCHRONIZE)
    for signature in (late.SIGNATURE, closing.SIGNATURE):
        op.execute(f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC")
    op.execute(
        f"GRANT EXECUTE ON FUNCTION gmi.{closing.SIGNATURE} "
        "TO gmi_authenticated_runtime"
    )
    queue_guard = connection.scalar(
        text("SELECT pg_get_functiondef('gmi.guard_model_queue()'::regprocedure)")
    )
    if not isinstance(queue_guard, str):
        raise ValueError("Model queue guard predecessor unavailable.")
    op.execute(settlement_guard(queue_guard))
    op.execute(expiry.REAP)
    op.execute(expiry.OWNED)
    for signature in expiry.SIGNATURES:
        op.execute(f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC")
    op.execute(
        "GRANT EXECUTE ON FUNCTION gmi.maintain_owned_daily_products(uuid) "
        "TO gmi_authenticated_runtime"
    )
    claim = connection.scalar(
        text(
            "SELECT pg_get_functiondef('gmi.claim_model_recovery(uuid)'::regprocedure)"
        )
    )
    following = connection.scalar(
        text("SELECT pg_get_functiondef('gmi.next_model_recovery()'::regprocedure)")
    )
    if not isinstance(claim, str) or not isinstance(following, str):
        raise ValueError("Product maintenance predecessor unavailable.")
    op.execute(
        replace_once(
            claim,
            "    IF NOT EXISTS(SELECT 1 FROM gmi.model_recovery_control",
            "    PERFORM gmi.reap_daily_products(NULL);\n"
            "    IF NOT EXISTS(SELECT 1 FROM gmi.model_recovery_control",
        )
    )
    following = replace_once(
        following,
        "    SELECT CASE WHEN EXISTS",
        "    SELECT min(due) FROM (\n    SELECT CASE WHEN EXISTS",
    )
    op.execute(
        replace_once(
            following,
            "    ELSE NULL END\n",
            "    ELSE NULL END AS due\n    UNION ALL\n"
            + expiry.NEXT_DEADLINES
            + ") product_deadlines\n",
        )
    )
    op.execute(f"REVOKE ALL ON FUNCTION gmi.{abandonment.SIGNATURE} FROM PUBLIC")
    op.execute(
        f"GRANT EXECUTE ON FUNCTION gmi.{abandonment.SIGNATURE} "
        "TO gmi_authenticated_runtime"
    )
    record = connection.execute(
        text("SELECT pg_get_functiondef(to_regprocedure(:s))"),
        {"s": "gmi.record_model_execution(uuid,text,uuid,text,jsonb,jsonb)"},
    ).scalar_one()
    if not isinstance(record, str):
        raise ValueError("Model execution predecessor unavailable.")
    op.execute(
        replace_once(
            record,
            "    SELECT * INTO prior FROM gmi.model_executions",
            "    IF EXISTS(SELECT 1 FROM gmi.model_request_abandonments "
            "WHERE kind=p_kind AND operation_id=p_operation)\n"
            "    THEN RAISE EXCEPTION 'Model request was abandoned.'; END IF;\n"
            "    SELECT * INTO prior FROM gmi.model_executions",
        )
    )
    observed_record = connection.scalar(
        text(
            "SELECT pg_get_functiondef("
            "'gmi.record_model_execution(uuid,text,uuid,text,jsonb,jsonb)'::regprocedure)"
        )
    )
    if not isinstance(observed_record, str):
        raise ValueError("Late observation predecessor unavailable.")
    op.execute(
        replace_once(
            observed_record,
            "    RETURN true;\nEND;\n",
            "    PERFORM gmi.reconcile_daily_product(p_kind,p_operation,p_stage);\n"
            "    IF prior.response_id IS NULL THEN\n"
            "        UPDATE gmi.model_recovery_jobs j SET next_at=least(j.next_at,\n"
            "            clock_timestamp()+interval '60 seconds')\n"
            "        WHERE j.kind=p_kind AND j.operation_id=p_operation "
            "AND j.stage=p_stage\n"
            "            AND j.state='waiting' AND j.attempts<4\n"
            "            AND j.deadline>clock_timestamp();\n"
            "    END IF;\n"
            "    RETURN true;\nEND;\n",
        )
    )
    for recovery_name in ("reconcile_model_cost", "reconcile_bound_model_cost"):
        recovery = connection.scalar(
            text("SELECT pg_get_functiondef(to_regprocedure(:signature))"),
            {"signature": f"gmi.{recovery_name}(text,uuid,text,text,jsonb)"},
        )
        if not isinstance(recovery, str):
            raise ValueError("Late settlement predecessor unavailable.")
        recovery = replace_once(
            recovery,
            "        RETURN to_jsonb(receipt);",
            "        PERFORM gmi.reconcile_daily_product(p_kind,p_operation,p_stage);\n"
            "        RETURN to_jsonb(receipt);",
        )
        op.execute(
            replace_once(
                recovery,
                "    RETURN to_jsonb(receipt);\nEND;\n",
                "    PERFORM gmi.reconcile_daily_product(p_kind,p_operation,p_stage);\n"
                "    RETURN to_jsonb(receipt);\nEND;\n",
            )
        )
    op.execute(f"REVOKE ALL ON FUNCTION gmi.{policy.SIGNATURE} FROM PUBLIC")
    op.execute(
        f"GRANT EXECUTE ON FUNCTION gmi.{policy.SIGNATURE} TO gmi_operator_runtime"
    )
    for signature in (
        "adopt_password_revalidation(uuid,text,text,text,text,text,text,text,text,"
        "uuid[],integer,integer)",
        "expand_password_revalidation(uuid,uuid)",
        "adopt_password_absence(uuid)",
    ):
        body = connection.execute(
            text("SELECT pg_get_functiondef(to_regprocedure(:s))"),
            {"s": "gmi." + signature},
        ).scalar_one()
        if not isinstance(body, str):
            raise ValueError("Daily product predecessor unavailable.")
        op.execute(
            replace_once(
                body,
                "gmi.security_contract_version()<>'gml-security-v20-auto-recovery'",
                "gmi.security_contract_version()<>'gml-security-v21-daily-product'",
            )
        )
    op.execute("""
CREATE OR REPLACE FUNCTION gmi.security_contract_version() RETURNS text
LANGUAGE sql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog AS $contract$
    SELECT 'gml-security-v21-daily-product'::text
$contract$;
""")
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")


def downgrade() -> None:
    raise RuntimeError("Preserve daily usage, immutable attempts and policy audit.")
