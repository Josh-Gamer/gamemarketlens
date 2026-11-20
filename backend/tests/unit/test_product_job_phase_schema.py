"""Dormant checkpoint SQL contracts; these are not native PostgreSQL execution.

The successor's isolated database verifier still owns SQL compilation, RLS,
malformed JSON cases, current password/owner/fence checks and historical readback.
No test here installs a migration, calls a database or grants dispatch authority.
"""

from __future__ import annotations

import ast
from pathlib import Path
from typing import TYPE_CHECKING

from game_market_intel.product_job_checkpoint import ProductJobCheckpoint
from game_market_intel.storage.postgresql import product_job_phase_schema as sql

if TYPE_CHECKING:
    from test_product_job_checkpoint import frozen
else:
    from tests.unit.test_product_job_checkpoint import frozen


def test_checkpoint_storage_is_nullable_addition_without_writer_or_activation() -> None:
    assert sql.DDL.count("ADD COLUMN") == 2
    assert "execution_checkpoint_content bytea," in sql.DDL
    assert "execution_checkpoint_sha256 text," in sql.DDL
    assert "content IS NULL AND execution_checkpoint_sha256 IS NULL" in sql.DDL
    assert f"BETWEEN 1 AND {sql.MAX_CHECKPOINT_BYTES}" in sql.DDL
    assert "encode(sha256(execution_checkpoint_content),'hex')" in sql.DDL
    for forbidden in ("DEFAULT", "UPDATE", "DELETE", "DROP", "CREATE TRIGGER"):
        assert forbidden not in sql.DDL
    module = ast.parse(Path(sql.__file__).read_text(encoding="utf-8"))
    # Imports cannot activate a successor or invoke any installer.
    assert all(
        isinstance(node, (ast.Expr, ast.Assign, ast.FunctionDef))
        for node in module.body
    )
    assert all(
        isinstance(node.value, ast.Constant)
        for node in module.body
        if isinstance(node, ast.Expr)
    )


def test_checkpoint_has_three_explicit_interfaces_and_only_one_runtime_read() -> None:
    assert sql.FUNCTION_OWNER == "gmi_auth_function_owner"
    signatures = (
        sql.INVENTORY_SIGNATURE,
        sql.VALIDATE_SIGNATURE,
        sql.READ_SIGNATURE,
    )
    assert sql.security_statements() == (
        *(
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC"
            for signature in signatures
        ),
        f"GRANT EXECUTE ON FUNCTION gmi.{sql.READ_SIGNATURE} "
        "TO gmi_authenticated_runtime",
    )
    assert "SECURITY INVOKER" in sql.INVENTORY
    assert "SECURITY INVOKER" in sql.VALIDATE
    assert "SECURITY DEFINER" in sql.READ
    for statement in (sql.INVENTORY, sql.VALIDATE, sql.READ):
        assert statement.count("CREATE FUNCTION") == 1
        assert "SET search_path=pg_catalog,gmi,pg_temp" in statement
        for forbidden in ("UPDATE gmi.", "INSERT INTO", "DELETE FROM", "GRANT "):
            assert forbidden not in statement


def test_inventory_is_derived_from_frozen_v7_not_from_checkpoint_phase_names() -> None:
    assert (
        "p_policy->>'version' IS DISTINCT FROM 'uniform-research-policy-v7'"
        in sql.INVENTORY
    )
    assert "profiles*114+histories*102+30" in sql.INVENTORY
    assert "subjects*98+630" in sql.INVENTORY
    assert "((profiles*114+histories*102+1980+59)/60)*60" in sql.INVENTORY
    assert "subjects>greatest(1,profiles)" in sql.INVENTORY
    assert "total_seconds-occupied<60" in sql.INVENTORY
    assert "gmi.product_job_phase_inventory(frozen.policy," in sql.VALIDATE
    assert "value->'inventory' IS DISTINCT FROM inventory" in sql.VALIDATE
    assert "attempt.state->'execution_budget' IS DISTINCT FROM budget" in sql.VALIDATE
    assert (
        "j.execution_deadline IS DISTINCT FROM j.execution_started_at+" in sql.VALIDATE
    )
    assert (
        "plan->>'version' IS DISTINCT FROM 'automatic-research-plan-v5'" in sql.VALIDATE
    )
    assert "'version','automatic-product-v4'" in sql.VALIDATE


def test_sql_closed_receipt_and_quote_shapes_follow_the_pure_serialization() -> None:
    plan, quote, _ = frozen()
    assert plan.created_at > quote.quoted_at
    assert set(ProductJobCheckpoint.model_fields) == {
        "version",
        "owner_user_id",
        "request_id",
        "request_sha256",
        "quote_sha256",
        "plan_sha256",
        "execution_started_at",
        "execution_deadline",
        "inventory",
        "completed",
        "current",
    }
    assert set(quote.model_dump()) == {
        "version",
        "phase_inventory",
        "owner_user_id",
        "request_id",
        "request_sha256",
        "quoted_at",
        "kind",
        "stages",
        "execution_seconds",
        "policy_revision",
        "policy_sha256",
        "selected_object_sha256",
        "collection_budget",
    }
    planned_stage_keys = {
        "native_language",
        "cost_policy",
        "execution",
        "stage",
        "reserved_units",
        "state",
        "claimed_at",
        "dispatched_at",
        "settled_at",
        "actual_units",
        "reconciled_at",
        "late_invocation_observed_at",
        "abandonment",
    }
    # The checkpoint compares the frozen quote, before any recovery assessment.
    assert quote.stages
    for stage in quote.stages:
        assert set(stage.model_dump(mode="json")) == planned_stage_keys
    assert "quote->'stages' IS DISTINCT FROM expected_quote_stages" in sql.VALIDATE
    assert "j.reserved_units IS DISTINCT FROM total_risk" in sql.VALIDATE
    assert "jsonb_typeof(quote->'quoted_at') IS DISTINCT FROM 'string'" in sql.VALIDATE
    assert "(quote->>'quoted_at')::timestamptz>j.execution_started_at" in sql.VALIDATE
    assert "quote->>'plan_sha256'" not in sql.VALIDATE
    # A numeric JSON value must not match an all-digit hash through ->> coercion.
    for name, fields in (
        ("plan", ("request_sha256", "selected_object_sha256")),
        ("quote", ("request_sha256", "policy_sha256", "selected_object_sha256")),
    ):
        for field in fields:
            assert (
                f"jsonb_typeof({name}->'{field}') IS DISTINCT FROM 'string'"
                in sql.VALIDATE
            )


def test_terminal_quote_cleanup_is_not_recreated_or_an_expired_clock_gate() -> None:
    assert "IF j.quote_content IS NOT NULL THEN" in sql.VALIDATE
    assert "encode(sha256(j.quote_content),'hex')" in sql.VALIDATE
    assert "ELSIF j.closed_at IS NULL OR j.command_content IS NOT NULL" in sql.VALIDATE
    assert "j.credential_digest IS NOT NULL" in sql.VALIDATE
    assert (
        "j.state NOT IN('completed','partial','failed','cancelled','expired')"
        in sql.VALIDATE
    )
    assert "Live product checkpoint lost its accepted quote." in sql.VALIDATE
    assert (
        "frozen.sha256 IS DISTINCT FROM encode(sha256(frozen.content),'hex')"
        in sql.VALIDATE
    )
    for statement in (sql.INVENTORY, sql.VALIDATE, sql.READ):
        for forbidden in (
            "clock_timestamp()",
            "statement_timestamp()",
            "now()",
            "validate_uniform_research_policy(",
            "require_product_job_lease(",
        ):
            assert forbidden not in statement


def test_prefix_clocks_and_original_journal_are_checked_without_advancing() -> None:
    for boundary in (
        "completed+entered>jsonb_array_length(phases)",
        "row_value->'phase' IS DISTINCT FROM phase_value->'phase'",
        "index_value=0 AND began<>j.execution_started_at",
        "ends<>began+make_interval(secs=>(phase_value->>'seconds')::integer)",
        "finished<began OR finished>=ends",
        "reference->>'report_id' IS DISTINCT FROM original->>'report_id'",
        "reference->>'content_sha256' IS DISTINCT FROM original->>'content_sha256'",
        "a.sha256=encode(sha256(a.content),'hex')",
        "COALESCE(stage->>'state','')<>ALL(allowed)",
    ):
        assert boundary in sql.VALIDATE
    assert (
        "source closure, C output/absence seals and model fee fencing remain"
        in sql.VALIDATE
    )
    assert "RETURN value;" in sql.VALIDATE
    assert "awaiting_auth" not in sql.VALIDATE


def test_read_rechecks_current_owner_and_password_and_exact_optional_worker() -> None:
    assert (
        sql.READ.index("password_policy_lock()")
        < sql.READ.index("PERFORM user_id FROM gmi.users")
        < sql.READ.index("request_id=p_request FOR UPDATE")
    )
    for required in (
        "app.current_user_id",
        "gmi.password_business_guard(p_owner)",
        "(worker IS NULL)<>(fence_value IS NULL)",
        "job.worker_id IS DISTINCT FROM worker",
        "job.fence IS DISTINCT FROM fence_value",
        "gmi.validate_product_job_checkpoint(job,job.execution_checkpoint_content)",
        "job.execution_checkpoint_content IS NULL "
        "AND job.execution_checkpoint_sha256 IS NULL",
    ):
        assert required in sql.READ
    for forbidden in (
        "lock_daily_product_execution",
        "research_cost_control",
        "lease_expires_at",
        "session_deadline",
        "set_config(",
        "close_unfinished",
        "dispatch",
    ):
        # The explanatory comment can mention dispatch; executable body cannot.
        body = "\n".join(
            line for line in sql.READ.splitlines() if not line.lstrip().startswith("--")
        )
        assert forbidden not in body
