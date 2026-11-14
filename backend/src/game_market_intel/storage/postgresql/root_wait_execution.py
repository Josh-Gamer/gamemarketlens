"""SC55 binds new root clocks to the existing request and cost reservation."""

from collections.abc import Callable

from game_market_intel.storage.postgresql.private_research_upgrade import replace_once
from game_market_intel.storage.postgresql.root_wait_policy import (
    TRANSFORMS as POLICY_TRANSFORMS,
)

# Literal installed SQL retains exact whitespace.
# ruff: noqa: E501


def cost_receipt(previous: str) -> str:
    value = replace_once(
        previous,
        "    account gmi.research_cost_owners%ROWTYPE;",
        """    account gmi.research_cost_owners%ROWTYPE;
    result jsonb; attempt gmi.daily_product_attempts%ROWTYPE;
    root_budget jsonb; root_started timestamptz;""",
    )
    return replace_once(
        value,
        """    RETURN gmi.research_cost_command_before_trial(
        p_owner,p_operation,p_action,p_stage,p_policy,p_amount);""",
        """    result:=gmi.research_cost_command_before_trial(
        p_owner,p_operation,p_action,p_stage,p_policy,p_amount);
    IF p_action='reserve' AND result->>'outcome'='reserved' THEN
        SELECT a.* INTO attempt FROM gmi.daily_product_operations o
            JOIN gmi.daily_product_attempts a ON a.owner_user_id=o.owner_user_id
                AND a.attempt_id=o.attempt_id
            WHERE o.owner_user_id=p_owner AND o.kind='research' AND o.operation_id=p_operation;
        root_budget:=attempt.state->'execution_budget';
        IF root_budget ? 'root_wait' THEN
            PERFORM gmi.automatic_product_seconds(root_budget);
            SELECT deadline-interval '1140 seconds' INTO root_started FROM gmi.model_queue
                WHERE kind='research' AND operation_id=p_operation
                  AND owner_user_id=p_owner AND state='running';
            IF root_started IS NULL OR NOT isfinite(root_started)
            THEN RAISE EXCEPTION 'Root reservation clock unavailable.'; END IF;
            result:=result || jsonb_build_object('root_window',jsonb_build_object(
                'profile',root_budget->'root_wait','owner_user_id',p_owner,
                'request_id',attempt.attempt_id,'request_sha256',attempt.state->'request_sha256',
                'operation_id',p_operation,'plan_sha256',root_budget->'plan_sha256',
                'started_at',root_started,'deadline_at',root_started+interval '1110 seconds'));
        END IF;
    END IF;
    RETURN result;""",
    )


def model_queue(previous: str) -> str:
    value = replace_once(
        previous,
        "    ticket gmi.model_queue%ROWTYPE;",
        "    ticket gmi.model_queue%ROWTYPE; root_budget jsonb;",
    )
    return replace_once(
        value,
        "        IF selected_kind='strategy' AND (item->'plan') ? 'strategic_wait' THEN",
        """        IF selected_kind='research' THEN
            SELECT a.state->'execution_budget' INTO root_budget
                FROM gmi.daily_product_operations o
                JOIN gmi.daily_product_attempts a ON a.owner_user_id=o.owner_user_id
                    AND a.attempt_id=o.attempt_id
                WHERE o.owner_user_id=(item->>'owner_user_id')::uuid
                    AND o.kind='research' AND o.operation_id=identifier;
            IF root_budget ? 'root_wait' THEN
                PERFORM gmi.automatic_product_seconds(root_budget);
                -- Extend the running deadline fixed immediately above exactly once.
                -- The root cost row has no created_at; queue creation includes waiting.
                UPDATE gmi.model_queue SET deadline=deadline+interval '840 seconds'
                    WHERE kind=selected_kind AND operation_id=identifier
                      AND owner_user_id=(item->>'owner_user_id')::uuid AND state='running';
                IF NOT FOUND THEN RAISE EXCEPTION 'Root queue clock unavailable.'; END IF;
            END IF;
        END IF;
        IF selected_kind='strategy' AND (item->'plan') ? 'strategic_wait' THEN""",
    )


def joint_clock(previous: str) -> str:
    value = replace_once(
        previous,
        "    current_time_utc timestamptz;",
        "    current_time_utc timestamptz; root_budget jsonb; root_deadline timestamptz;",
    )
    value = replace_once(
        value,
        "        INSERT INTO gmi.joint_runs VALUES(p_run,p_owner,p_manifest,p_scope,",
        """        root_deadline:=current_time_utc+interval '240 seconds';
        SELECT a.state->'execution_budget' INTO root_budget
            FROM gmi.daily_product_operations o
            JOIN gmi.daily_product_attempts a ON a.owner_user_id=o.owner_user_id
                AND a.attempt_id=o.attempt_id
            WHERE o.owner_user_id=p_owner AND o.kind='research' AND o.operation_id=p_run;
        IF root_budget ? 'root_wait' THEN
            PERFORM gmi.automatic_product_seconds(root_budget);
            SELECT deadline-interval '30 seconds' INTO root_deadline
                FROM gmi.model_queue WHERE kind='research' AND operation_id=p_run
                    AND owner_user_id=p_owner AND state='running';
            IF root_deadline IS NULL OR NOT isfinite(root_deadline)
               OR root_deadline<=clock_timestamp()
               OR NULLIF(current_setting('app.password_deadline',true),'')::timestamptz
                    IS NULL
               OR NULLIF(current_setting('app.password_deadline',true),'')::timestamptz<root_deadline
            THEN RAISE EXCEPTION 'Root joint clock unavailable.'; END IF;
        END IF;
        INSERT INTO gmi.joint_runs VALUES(p_run,p_owner,p_manifest,p_scope,""",
    )
    return replace_once(
        value,
        "            current_time_utc,current_time_utc+interval '240 seconds',false);",
        "            current_time_utc,root_deadline,false);",
    )


TRANSFORMS: dict[str, Callable[[str], str]] = {
    **POLICY_TRANSFORMS,
    "research_cost_command(uuid,uuid,text,text,jsonb,bigint)": cost_receipt,
    "guard_model_queue()": model_queue,
    "joint_source_command_before_trial(uuid,uuid,text,uuid,text,uuid,uuid,text,text,integer)": joint_clock,
}
