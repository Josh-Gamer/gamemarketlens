"""Candidate automatic model authority over the existing strategic fee ledger.

No migration or activation is implicit. Historical fixed-plan calls retain their
catalog checks; an automatic operation can never fall back to that catalog.
"""

# Reviewed, exact predecessor SQL excerpts.
# ruff: noqa: E501

from sqlalchemy import text
from sqlalchemy.engine import Connection

from game_market_intel.storage.postgresql import automatic_original_schema as original
from game_market_intel.storage.postgresql.competition_model_commands import (
    COMMAND_SIGNATURE,
    GUARD_SIGNATURE,
)
from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.source_schedule_upgrade import body

SIGNATURE = "automatic_strategy_allowed(uuid,text,uuid,jsonb)"
AUTHORITY = """
CREATE FUNCTION gmi.automatic_strategy_allowed(p_owner uuid,p_report text,p_run uuid,p_plan jsonb)
RETURNS boolean LANGUAGE plpgsql VOLATILE PARALLEL UNSAFE SECURITY INVOKER
SET search_path=pg_catalog,gmi,pg_temp AS $automatic_strategy$
DECLARE execution gmi.automatic_research_plans%ROWTYPE;
    collected gmi.competition_collection_runs%ROWTYPE;
BEGIN
    SELECT e.* INTO execution FROM gmi.daily_product_operations o
        JOIN gmi.automatic_research_plans e USING(owner_user_id,attempt_id)
        WHERE o.owner_user_id=p_owner AND o.kind='strategy' AND o.operation_id=p_run;
    IF execution.attempt_id IS NULL THEN
        RETURN NOT EXISTS(SELECT 1 FROM gmi.automatic_collection_targets WHERE run_id=p_run)
            AND EXISTS(SELECT 1 FROM gmi.strategy_control
                WHERE owner_user_id=p_owner AND enabled AND plan=p_plan);
    END IF;
    IF gmi.automatic_original_allowed(p_owner,p_report,p_run,p_plan) THEN RETURN true; END IF;
    SELECT * INTO collected FROM gmi.competition_collection_runs
        WHERE owner_user_id=p_owner AND run_id=p_run AND report_id=p_report;
    RETURN collected.product_attempt_id=execution.attempt_id
        AND collected.product_request_sha256=execution.request_sha256
        AND collected.plan->'model_plan'=p_plan AND p_plan=execution.plan->'model_plan'
        AND execution.session_id=NULLIF(current_setting('app.password_session_id',true),'')::uuid
        AND execution.credential_digest=decode(NULLIF(current_setting('app.password_credential_digest',true),''),'hex')
        AND execution.session_policy=NULLIF(current_setting('app.password_policy_version',true),'')
        AND EXISTS(SELECT 1 FROM gmi.automatic_collection_candidates c
            WHERE c.owner_user_id=p_owner AND c.run_id=p_run
                AND c.sha256=collected.binding_sha256 AND c.binding->'plan'=collected.plan)
        AND gmi.automatic_collection_allowed(p_owner,execution.attempt_id,p_run,collected.plan);
END;
$automatic_strategy$;
"""


def command_body(previous: str) -> str:
    value = replace_once(
        previous,
        """        IF configuration.owner_user_id IS NULL OR NOT configuration.enabled
           OR configuration.plan IS DISTINCT FROM p_plan""",
        """        IF gmi.automatic_strategy_allowed(p_owner,p_report,p_run,p_plan) IS DISTINCT FROM true""",
    )
    return replace_once(
        value,
        """        competition:=gmi.competition_model_guard(""",
        """        PERFORM gmi.automatic_original_guard(
            p_owner,p_report,p_run,p_action,p_binding,p_inputs,p_payload);
        competition:=gmi.competition_model_guard(""",
    )


def guard_body(previous: str) -> str:
    value = replace_once(
        previous,
        """       OR NOT EXISTS(SELECT 1 FROM gmi.competition_collection_control
           WHERE owner_user_id=p_owner AND enabled AND plan=item.plan)""",
        """       OR gmi.automatic_collection_allowed(p_owner,item.product_attempt_id,p_run,item.plan) IS DISTINCT FROM true""",
    )
    return replace_once(
        value,
        """    IF stamp>=item.created_at+make_interval(secs=>(item.plan->>'deadline_seconds')::integer)""",
        """    IF stamp>=(CASE WHEN parent.state#>>'{execution_budget,version}'='automatic-product-v1'
            THEN least(gmi.daily_product_deadline(parent.state),
                item.created_at+make_interval(secs=>
                    (parent.state#>>'{execution_budget,profiles}')::integer*114
                    +(parent.state#>>'{execution_budget,histories}')::integer*102+510))
            ELSE item.created_at+make_interval(secs=>(item.plan->>'deadline_seconds')::integer) END)""",
    )


def recovery_body(previous: str) -> str:
    return replace_once(
        previous,
        """    IF account.owner_user_id IS NULL OR configuration.owner_user_id IS NULL
       OR configuration.enabled""",
        """    IF account.owner_user_id IS NULL OR (CASE WHEN EXISTS(
        SELECT 1 FROM gmi.daily_product_operations o
            JOIN gmi.automatic_research_plans e USING(owner_user_id,attempt_id)
            WHERE o.owner_user_id=item.owner_user_id AND o.kind='strategy' AND o.operation_id=p_run)
        THEN NOT EXISTS(SELECT 1 FROM gmi.uniform_research_control
            WHERE singleton=1 AND NOT enabled)
        ELSE configuration.owner_user_id IS NULL OR configuration.enabled END)""",
    )


def install_components(connection: Connection) -> None:
    """After automatic candidate persistence, in the same admitted transaction."""
    definitions = (
        original.ALLOWED,
        original.REGISTER,
        original.GUARD,
        AUTHORITY,
        command_body(body(connection, COMMAND_SIGNATURE)),
        guard_body(body(connection, GUARD_SIGNATURE)),
        recovery_body(
            body(connection, "recover_strategy(uuid,timestamp with time zone)")
        ),
    )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(original.DDL)
    connection.exec_driver_sql("GRANT CREATE ON SCHEMA gmi TO gmi_auth_function_owner")
    connection.exec_driver_sql("SET LOCAL ROLE gmi_auth_function_owner")
    for definition in definitions:
        connection.execute(text(definition))
    for signature in (
        SIGNATURE,
        original.ALLOWED_SIGNATURE,
        original.REGISTER_SIGNATURE,
        original.GUARD_SIGNATURE,
    ):
        connection.exec_driver_sql(
            f"REVOKE ALL ON FUNCTION gmi.{signature} FROM PUBLIC"
        )
    connection.exec_driver_sql(
        f"GRANT EXECUTE ON FUNCTION gmi.{original.REGISTER_SIGNATURE} "
        "TO gmi_authenticated_runtime"
    )
    connection.exec_driver_sql("SET LOCAL ROLE gmi_schema_owner")
    connection.exec_driver_sql(
        "REVOKE CREATE ON SCHEMA gmi FROM gmi_auth_function_owner"
    )
    connection.exec_driver_sql("RESET ROLE")
