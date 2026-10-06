"""Persist bound model termination independently of financial settlement."""

from collections.abc import Sequence

from sqlalchemy import text

from alembic import op
from game_market_intel.storage.postgresql.model_execution_fencing import (
    STRATEGY_COMMAND,
)
from game_market_intel.storage.postgresql.model_execution_reconciliation import (
    RECONCILE_AFTER_EXECUTION,
)
from game_market_intel.storage.postgresql.model_execution_release import RELEASE
from game_market_intel.storage.postgresql.model_execution_schema import (
    DDL,
    ITEM,
    RECORD,
)
from game_market_intel.storage.postgresql.model_recovery_catalog import (
    admit_model_recovery_catalog,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once

revision: str = "r4me0045"
down_revision: str | Sequence[str] | None = "r4mr0044"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    connection = op.get_bind()
    admit_model_recovery_catalog(connection)
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("SET LOCAL lock_timeout='3s'")
    op.execute("SET LOCAL statement_timeout='10s'")
    op.execute(DDL)
    for table, permissions in (
        ("model_executions", "SELECT,INSERT,UPDATE"),
        ("model_execution_releases", "SELECT,INSERT"),
    ):
        op.execute(f"ALTER TABLE gmi.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE gmi.{table} FORCE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON gmi.{table} FROM PUBLIC")
        op.execute(f"GRANT {permissions} ON gmi.{table} TO gmi_auth_function_owner")
        op.execute(
            f"CREATE POLICY {table}_functions ON gmi.{table} "
            "TO gmi_auth_function_owner USING(true) WITH CHECK(true)"
        )
        op.execute(f"GRANT SELECT ON gmi.{table} TO gmi_operator_runtime")
        op.execute(
            f"CREATE POLICY {table}_operator ON gmi.{table} "
            "FOR SELECT TO gmi_operator_runtime USING(true)"
        )
    constraints = (
        connection.execute(
            text(
                "SELECT conname FROM pg_constraint WHERE "
                "conrelid='gmi.strategy_attempts'::regclass AND contype='c' "
                "AND pg_get_constraintdef(oid) LIKE '%slot_released%'"
            )
        )
        .scalars()
        .all()
    )
    if len(constraints) != 1:
        raise ValueError("Model execution predecessor constraint is ambiguous.")
    name = connection.dialect.identifier_preparer.quote(constraints[0])
    op.execute(f"ALTER TABLE gmi.strategy_attempts DROP CONSTRAINT {name}")
    op.execute("""
ALTER TABLE gmi.strategy_attempts ADD CONSTRAINT strategy_execution_release CHECK(
    NOT slot_released OR (
        state IN ('completed','failed') AND
        synthesis_state IN ('settled','released') AND
        review_state IN ('settled','released')
    ) OR (
        state='uncertain' AND synthesis_state<>'reserved' AND review_state<>'reserved'
        AND (synthesis_state='dispatched' OR review_state='dispatched')
    )
);
""")
    op.execute("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    op.execute("SET LOCAL ROLE gmi_auth_function_owner")
    for statement in (
        ITEM,
        RECORD,
        RELEASE,
        RECONCILE_AFTER_EXECUTION,
        STRATEGY_COMMAND,
    ):
        op.execute(statement)
    for signature in (
        "model_execution_item(uuid,text,uuid)",
        "record_model_execution(uuid,text,uuid,text,jsonb,jsonb)",
        "release_model_execution(uuid,text,uuid)",
    ):
        op.execute(f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC")
    # The internal reader includes completion proof and is never externally callable.
    for signature in (
        "record_model_execution(uuid,text,uuid,text,jsonb,jsonb)",
        "release_model_execution(uuid,text,uuid)",
    ):
        op.execute(
            f"GRANT EXECUTE ON FUNCTION gmi.{signature} TO gmi_authenticated_runtime"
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
            raise ValueError("Model execution predecessor is unavailable.")
        op.execute(
            replace_once(
                body,
                "gmi.security_contract_version()<>'gml-security-v14-model-recovery'",
                "gmi.security_contract_version()<>'gml-security-v15-model-execution'",
            )
        )
    op.execute("""
CREATE OR REPLACE FUNCTION gmi.security_contract_version() RETURNS text
LANGUAGE sql IMMUTABLE PARALLEL SAFE SECURITY INVOKER
SET search_path=pg_catalog AS $contract$
    SELECT 'gml-security-v15-model-execution'::text
$contract$;
""")
    op.execute("SET LOCAL ROLE gmi_schema_owner")
    op.execute("REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner")


def downgrade() -> None:
    raise RuntimeError("Preserve model execution, monetary holds and release evidence.")
