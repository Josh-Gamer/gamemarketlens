"""Versioned maximum-input cost calibration; no automatic policy adoption."""

from collections.abc import Sequence

from sqlalchemy import text

from alembic import op
from game_market_intel.storage.postgresql import cost_input_schema
from game_market_intel.storage.postgresql.finite_model_risk_catalog import (
    admit_finite_risk_catalog,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

revision: str = "r1ci0050"
down_revision: str | Sequence[str] | None = "r4fr0049"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    admit_finite_risk_catalog(connection)
    op.execute("SET LOCAL lock_timeout='3s'")
    op.execute("SET LOCAL statement_timeout='10s'")
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    op.execute("""
DO $quiescent$ BEGIN
    PERFORM gmi.password_policy_lock();
    PERFORM pg_advisory_xact_lock(18413,14);
    PERFORM 1 FROM gmi.research_cost_control WHERE singleton=1 FOR UPDATE;
    IF EXISTS(SELECT 1 FROM gmi.research_cost_control WHERE enabled OR active_count<>0)
       OR EXISTS(SELECT 1 FROM gmi.research_cost_owners WHERE active_count<>0)
       OR EXISTS(SELECT 1 FROM gmi.model_queue
            WHERE state IN ('waiting','ready','running','recovering'))
    THEN RAISE EXCEPTION 'Close and drain model admission before input calibration.';
    END IF;
END $quiescent$;
""")
    for statement in cost_input_schema.statements():
        op.execute(statement)
    for name in cost_input_schema.FUNCTIONS:
        op.execute(f"REVOKE ALL ON FUNCTION gmi.{name}(uuid) FROM PUBLIC")
        op.execute(
            f"GRANT EXECUTE ON FUNCTION gmi.{name}(uuid) TO gmi_operator_runtime"
        )
    replacements = (
        (
            "configure_research_cost(jsonb,bigint,integer,boolean,"
            "uuid,bigint,integer,boolean)",
            "p_policy->>'bound_method' IS DISTINCT FROM 'responses-full-context-v1'",
            """(
               p_policy->>'bound_method' IS DISTINCT FROM 'responses-full-context-v1'
               AND p_policy IS DISTINCT FROM '__NEW_POLICY__'::jsonb)""".replace(
                "__NEW_POLICY__", cost_input_schema.new_policy_json()
            ),
        ),
        (
            "configure_strategy(uuid,jsonb,boolean)",
            "AND cost->>'version'='strategic-core-gpt6-v1'",
            """AND (
                (cost->>'version'='strategic-core-gpt6-v1'
                 AND cost->>'bound_method'='responses-full-context-v1')
                OR (cost->>'version'='strategic-core-gpt6-v2'
                 AND cost->>'bound_method'='responses-max-input-v1'))""",
        ),
        *(
            (
                signature,
                "gmi.security_contract_version()<>'gml-security-v18-finite-risk'",
                "gmi.security_contract_version()<>'gml-security-v19-cost-input'",
            )
            for signature in (
                "adopt_password_revalidation(uuid,text,text,text,text,text,text,text,"
                "text,uuid[],integer,integer)",
                "expand_password_revalidation(uuid,uuid)",
                "adopt_password_absence(uuid)",
            )
        ),
    )
    for signature, old, new in replacements:
        body = connection.execute(
            text("SELECT pg_get_functiondef(to_regprocedure(:s))"),
            {"s": "gmi." + signature},
        ).scalar_one()
        if not isinstance(body, str):
            raise ValueError("Cost input predecessor unavailable.")
        op.execute(replace_once(body, old, new))
    op.execute("""
CREATE OR REPLACE FUNCTION gmi.security_contract_version() RETURNS text
LANGUAGE sql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog AS $contract$
    SELECT 'gml-security-v19-cost-input'::text
$contract$;
""")
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")


def downgrade() -> None:
    raise RuntimeError("Preserve calibrated policy and historical liabilities.")
