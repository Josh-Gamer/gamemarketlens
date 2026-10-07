"""Finite risk quarantine, retaining full unknown liabilities and existing limits."""

from collections.abc import Sequence

from sqlalchemy import text

from alembic import op
from game_market_intel.storage.postgresql import finite_attempt_admission
from game_market_intel.storage.postgresql.finite_model_risk_schema import (
    AVAILABILITY_FINITE,
    COMMAND_FINITE,
    CONFIGURE_FINITE,
)
from game_market_intel.storage.postgresql.model_queue_catalog import (
    admit_model_queue_catalog,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.private_visual_schedule import admit

revision: str = "r4fr0049"
down_revision: str | Sequence[str] | None = "r6vs0048"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    admit_model_queue_catalog(connection)
    admit(connection)
    op.execute("SET LOCAL lock_timeout='3s'")
    op.execute("SET LOCAL statement_timeout='10s'")
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    op.execute("""
DO $quiescent$ BEGIN
    PERFORM gmi.password_policy_lock();
    PERFORM 1 FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    IF EXISTS(SELECT 1 FROM gmi.research_cost_control WHERE enabled OR active_count<>0)
       OR EXISTS(SELECT 1 FROM gmi.model_queue
            WHERE state IN ('waiting','ready','running','recovering'))
    THEN RAISE EXCEPTION 'Close and drain model admission before finite risk adoption.';
    END IF;
END $quiescent$;
""")
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute(finite_attempt_admission.INDEXES)
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    for statement in (AVAILABILITY_FINITE, CONFIGURE_FINITE, COMMAND_FINITE):
        op.execute(statement)
    for signature, kind in (
        (
            "report_translation_command(uuid,text,uuid,text,uuid,jsonb,jsonb,bigint,bytea)",
            "translation",
        ),
        (
            "report_translation_version_command(uuid,text,uuid,text,uuid,jsonb,"
            "jsonb,bigint,bytea,text,text)",
            "versioned",
        ),
        (
            "strategy_command(uuid,text,uuid,text,text,uuid,text,jsonb,jsonb,bigint,bytea)",
            "strategy",
        ),
    ):
        body = connection.execute(
            text("SELECT pg_get_functiondef(to_regprocedure(:s))"),
            {"s": "gmi." + signature},
        ).scalar_one()
        if not isinstance(body, str):
            raise ValueError("Finite attempt predecessor unavailable.")
        op.execute(
            finite_attempt_admission.strategy(body)
            if kind == "strategy"
            else finite_attempt_admission.translation(
                body, versioned=kind == "versioned"
            )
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
            raise ValueError("Finite risk predecessor unavailable.")
        op.execute(
            replace_once(
                body,
                "gmi.security_contract_version()<>'gml-security-v17-model-queue'",
                "gmi.security_contract_version()<>'gml-security-v18-finite-risk'",
            )
        )
    op.execute("""
CREATE OR REPLACE FUNCTION gmi.security_contract_version() RETURNS text
LANGUAGE sql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog AS $contract$
    SELECT 'gml-security-v18-finite-risk'::text
$contract$;
""")
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")


def downgrade() -> None:
    raise RuntimeError("Preserve finite admission and unresolved fee evidence.")
